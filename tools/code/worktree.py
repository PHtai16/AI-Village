"""Git worktree isolation and governed self-healing verification/rollback (P18.13, P18.14)."""

from __future__ import annotations

import ast
import hashlib
import logging
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Callable, Iterable, Sequence

from pydantic import BaseModel, ConfigDict, Field

from engines.antigravity.diagnostics import redact_secrets

logger = logging.getLogger(__name__)

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
ALLOWED_SELF_HEAL_PREFIXES: tuple[str, ...] = (
    "core/",
    "engines/",
    "tools/",
    "api/",
    "ui/src/",
    "tests/",
    "docs/",
    "storage/",
)
FORBIDDEN_CORE_AST_ROOTS: frozenset[str] = frozenset(
    {"sqlite3", "storage", "api", "ui", "fastapi", "starlette", "uvicorn", "requests", "httpx"}
)


def _normalize_rel_path(raw_path: str) -> str:
    return raw_path.strip().replace("\\", "/")


def is_protected_repo_path(
    rel_path: str,
    *,
    existing_migrations: Iterable[str] = (),
) -> str | None:
    """Return a violation message if ``rel_path`` is blocked for autonomous modification."""
    norm = _normalize_rel_path(rel_path)
    if not norm or norm.startswith("/") or ":" in norm.split("/", 1)[0]:
        return f"Absolute or empty path forbidden: {rel_path!r}"
    if ".." in norm.split("/"):
        return f"Path traversal forbidden: {rel_path!r}"

    lower = norm.lower()
    leaf = lower.rsplit("/", 1)[-1]
    if (leaf == ".env" or leaf.startswith(".env.")) and lower != ".env.example":
        return f"Protected secret file '{norm}' cannot be edited."
    if lower == ".runtime" or lower.startswith(".runtime/"):
        return f"Protected runtime directory '{norm}' cannot be edited."
    if lower == ".git" or lower.startswith(".git/"):
        return f"Protected git metadata '{norm}' cannot be edited."
    if lower == "agents.md":
        return "Protected governance document 'AGENTS.md' cannot be edited."
    if lower.startswith("core/governance/"):
        return f"Protected governance core '{norm}' cannot be edited."

    existing_norm = {_normalize_rel_path(m).lower() for m in existing_migrations}
    if lower in existing_norm:
        return f"Already-applied SQL migration '{norm}' cannot be modified."

    if not lower.startswith(ALLOWED_SELF_HEAL_PREFIXES):
        return f"Path '{norm}' is outside self-healing write allowlist."
    return None


class WorktreeSession(BaseModel):
    """Metadata describing an active isolated Git worktree for one task step."""

    model_config = ConfigDict(extra="forbid")

    task_id: str
    step_id: str
    branch_name: str
    worktree_path: str
    base_commit_sha: str


class WorktreeDiffAudit(BaseModel):
    """Deterministic diff, file-scope, and protected-path audit for a worktree."""

    model_config = ConfigDict(extra="forbid")

    branch_name: str
    worktree_path: str
    changed_files: list[str] = Field(default_factory=list)
    violations: list[str] = Field(default_factory=list)
    diff_check_ok: bool
    patch_sha256: str
    added_lines: int = Field(default=0, ge=0)
    deleted_lines: int = Field(default=0, ge=0)
    diff_preview: str = ""


class WorktreeVerificationReport(BaseModel):
    """Automated test, AST purity, and UI build gate result before approval."""

    model_config = ConfigDict(extra="forbid")

    passed: bool
    audit: WorktreeDiffAudit
    core_ast_ok: bool
    pytest_ok: bool | None = None
    ui_build_ok: bool | None = None
    detail: str


class WorktreeMergeResult(BaseModel):
    """Outcome of governed worktree merge with optional health-check auto-rollback."""

    model_config = ConfigDict(extra="forbid")

    merged: bool
    rolled_back: bool = False
    merge_commit_sha: str | None = None
    revert_commit_sha: str | None = None
    detail: str


def _run_git(cwd: Path, args: Sequence[str], *, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def _check_core_ast_purity(worktree_root: Path, changed_files: Sequence[str]) -> tuple[bool, str]:
    for rel in changed_files:
        norm = _normalize_rel_path(rel)
        if not (norm.startswith("core/") and norm.endswith(".py")):
            continue
        py_file = worktree_root / norm
        if not py_file.is_file():
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".", 1)[0]
                    if root_mod in FORBIDDEN_CORE_AST_ROOTS:
                        return False, f"Forbidden import '{alias.name}' in {norm}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".", 1)[0]
                if root_mod in FORBIDDEN_CORE_AST_ROOTS:
                    return False, f"Forbidden import from '{node.module}' in {norm}"
    return True, "core AST purity passed"


class GitWorktreeManager:
    """Manages isolated Git worktrees, protected-path audits, verified merges, and rollbacks."""

    def __init__(self, repo_root: Path, worktrees_root: Path) -> None:
        self._repo_root = Path(repo_root).resolve()
        self._worktrees_root = Path(worktrees_root).resolve()

    @staticmethod
    def _validate_id(value: str, field_name: str) -> str:
        cleaned = value.strip()
        if not _SAFE_ID_RE.fullmatch(cleaned):
            raise ValueError(f"{field_name} must match ^[A-Za-z0-9_-]{{1,64}}$.")
        return cleaned

    def branch_name(self, task_id: str, step_id: str) -> str:
        """Return canonical isolated branch name for one task step."""
        t = self._validate_id(task_id, "task_id")
        s = self._validate_id(step_id, "step_id")
        return f"ai-village/task-{t}-{s}"

    def worktree_path(self, task_id: str, step_id: str) -> Path:
        """Return isolated worktree path under ``worktrees_root``."""
        t = self._validate_id(task_id, "task_id")
        s = self._validate_id(step_id, "step_id")
        return (self._worktrees_root / t / s).resolve()

    def _existing_migrations(self) -> set[str]:
        mig_dir = self._repo_root / "storage" / "db" / "migrations"
        if not mig_dir.is_dir():
            return set()
        return {f"storage/db/migrations/{p.name}".lower() for p in mig_dir.iterdir() if p.is_file()}

    def create_worktree(
        self,
        task_id: str,
        step_id: str,
        *,
        base_ref: str = "HEAD",
        require_clean: bool = False,
    ) -> WorktreeSession:
        """Create an isolated worktree & branch without mutating the primary working tree."""
        if require_clean:
            st = _run_git(self._repo_root, ["status", "--porcelain"])
            if st.returncode != 0 or st.stdout.strip():
                raise RuntimeError("Repository has uncommitted changes while require_clean=True.")

        branch = self.branch_name(task_id, step_id)
        wt_path = self.worktree_path(task_id, step_id)
        wt_path.parent.mkdir(parents=True, exist_ok=True)
        if wt_path.exists():
            _run_git(self._repo_root, ["worktree", "remove", "--force", str(wt_path)])
            if wt_path.exists():
                shutil.rmtree(wt_path, ignore_errors=True)
        _run_git(self._repo_root, ["worktree", "prune"])

        head_res = _run_git(self._repo_root, ["rev-parse", base_ref])
        if head_res.returncode != 0:
            raise RuntimeError(f"Cannot resolve base_ref '{base_ref}': {head_res.stderr.strip()}")
        base_sha = head_res.stdout.strip()

        add_res = _run_git(self._repo_root, ["worktree", "add", "-B", branch, str(wt_path), base_sha])
        if add_res.returncode != 0:
            raise RuntimeError(f"git worktree add failed: {redact_secrets(add_res.stderr.strip())}")

        return WorktreeSession(
            task_id=task_id.strip(),
            step_id=step_id.strip(),
            branch_name=branch,
            worktree_path=str(wt_path),
            base_commit_sha=base_sha,
        )

    def _session_for(self, task_id: str, step_id: str) -> WorktreeSession:
        wt_path = self.worktree_path(task_id, step_id)
        if not wt_path.exists():
            raise KeyError(f"Worktree for '{task_id}/{step_id}' not found.")
        repo_head = _run_git(self._repo_root, ["rev-parse", "HEAD"])
        head_res = _run_git(wt_path, ["rev-parse", "HEAD"])
        base_sha = head_res.stdout.strip() if head_res.returncode == 0 else "HEAD"
        if repo_head.returncode == 0 and head_res.returncode == 0:
            mb = _run_git(wt_path, ["merge-base", repo_head.stdout.strip(), "HEAD"])
            if mb.returncode == 0 and mb.stdout.strip():
                base_sha = mb.stdout.strip()
        return WorktreeSession(
            task_id=task_id.strip(),
            step_id=step_id.strip(),
            branch_name=self.branch_name(task_id, step_id),
            worktree_path=str(wt_path),
            base_commit_sha=base_sha,
        )

    def inspect_diff(self, session: WorktreeSession) -> WorktreeDiffAudit:
        """Inspect modified + untracked files, whitespace checks, and protected-path rules."""
        wt = Path(session.worktree_path)
        st = _run_git(wt, ["status", "--porcelain"])
        changed: list[str] = []
        seen: set[str] = set()
        for raw_line in st.stdout.splitlines():
            if len(raw_line) < 4:
                continue
            path_part = raw_line[3:].strip()
            if " -> " in path_part:
                path_part = path_part.split(" -> ", 1)[1].strip()
            path_part = path_part.strip('"')
            norm = _normalize_rel_path(path_part)
            if norm and norm not in seen:
                seen.add(norm)
                changed.append(norm)

        # Include committed delta on the worktree branch relative to merge-base with base repo HEAD.
        committed_names = _run_git(wt, ["diff", "--name-only", session.base_commit_sha, "HEAD"])
        for raw_name in committed_names.stdout.splitlines():
            norm = _normalize_rel_path(raw_name)
            if norm and norm not in seen:
                seen.add(norm)
                changed.append(norm)

        diff_chk = _run_git(wt, ["diff", "--check"])
        diff_res = _run_git(wt, ["diff", session.base_commit_sha])
        diff_text = diff_res.stdout or ""
        added = sum(1 for ln in diff_text.splitlines() if ln.startswith("+") and not ln.startswith("+++"))
        deleted = sum(1 for ln in diff_text.splitlines() if ln.startswith("-") and not ln.startswith("---"))

        hasher = hashlib.sha256()
        hasher.update(diff_text.encode("utf-8", errors="replace"))
        for rel in sorted(changed):
            hasher.update(rel.encode("utf-8"))

        existing_migs = self._existing_migrations()
        violations: list[str] = []
        for rel in changed:
            v = is_protected_repo_path(rel, existing_migrations=existing_migs)
            if v is not None:
                violations.append(v)

        return WorktreeDiffAudit(
            branch_name=session.branch_name,
            worktree_path=session.worktree_path,
            changed_files=changed,
            violations=violations,
            diff_check_ok=(diff_chk.returncode == 0),
            patch_sha256=hasher.hexdigest(),
            added_lines=added,
            deleted_lines=deleted,
            diff_preview=redact_secrets(diff_text[:4000]),
        )

    def verify_worktree(
        self,
        session: WorktreeSession,
        *,
        pytest_targets: Sequence[str] = (),
        run_ui_build: bool = False,
    ) -> WorktreeVerificationReport:
        """Verify protected paths, whitespace, AST purity, optional pytest, and optional UI build."""
        audit = self.inspect_diff(session)
        wt = Path(session.worktree_path)
        ast_ok, ast_msg = _check_core_ast_purity(wt, audit.changed_files)

        pytest_ok: bool | None = None
        pytest_msg = ""
        if pytest_targets:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", *pytest_targets],
                cwd=str(wt),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=300,
            )
            pytest_ok = proc.returncode == 0
            pytest_msg = (proc.stdout or proc.stderr or "").strip()[-400:]

        ui_ok: bool | None = None
        ui_msg = ""
        if run_ui_build:
            proc_ui = subprocess.run(
                "npm --prefix ui run build" if sys.platform == "win32" else ["npm", "--prefix", "ui", "run", "build"],
                cwd=str(wt),
                shell=(sys.platform == "win32"),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
            )
            ui_ok = proc_ui.returncode == 0
            ui_msg = (proc_ui.stdout or proc_ui.stderr or "").strip()[-300:]

        passed = (
            not audit.violations
            and audit.diff_check_ok
            and ast_ok
            and (pytest_ok is not False)
            and (ui_ok is not False)
        )
        parts = [ast_msg]
        if audit.violations:
            parts.append(f"Protected violations: {audit.violations}")
        if not audit.diff_check_ok:
            parts.append("git diff --check failed")
        if pytest_msg:
            parts.append(f"pytest: {pytest_msg}")
        if ui_msg:
            parts.append(f"ui build: {ui_msg}")
        return WorktreeVerificationReport(
            passed=passed,
            audit=audit,
            core_ast_ok=ast_ok,
            pytest_ok=pytest_ok,
            ui_build_ok=ui_ok,
            detail=redact_secrets(" | ".join(parts)),
        )

    def merge_worktree(
        self,
        session: WorktreeSession,
        *,
        commit_message: str,
        health_check_fn: Callable[[], bool] | None = None,
    ) -> WorktreeMergeResult:
        """Safely merge an audited worktree branch into primary branch with optional auto-rollback."""
        audit = self.inspect_diff(session)
        if audit.violations:
            raise PermissionError("; ".join(audit.violations))

        wt = Path(session.worktree_path)
        st = _run_git(wt, ["status", "--porcelain"])
        if st.stdout.strip():
            _run_git(wt, ["add", "-A"])
            cm = _run_git(wt, ["commit", "-m", commit_message.strip()])
            if cm.returncode != 0:
                raise RuntimeError(f"Worktree commit failed: {redact_secrets(cm.stderr.strip())}")

        merge_res = _run_git(
            self._repo_root,
            ["merge", "--no-ff", "-m", commit_message.strip(), session.branch_name],
        )
        if merge_res.returncode != 0:
            _run_git(self._repo_root, ["merge", "--abort"])
            raise RuntimeError(f"MERGE_CONFLICT: {redact_secrets(merge_res.stderr.strip() or merge_res.stdout.strip())}")

        merge_sha = _run_git(self._repo_root, ["rev-parse", "HEAD"]).stdout.strip()
        if health_check_fn is not None:
            healthy = False
            try:
                healthy = bool(health_check_fn())
            except Exception as exc:
                logger.warning("Post-merge health check raised %s", exc)
            if not healthy:
                _run_git(self._repo_root, ["revert", "--no-edit", "-m", "1", "HEAD"])
                revert_sha = _run_git(self._repo_root, ["rev-parse", "HEAD"]).stdout.strip()
                return WorktreeMergeResult(
                    merged=False,
                    rolled_back=True,
                    merge_commit_sha=merge_sha,
                    revert_commit_sha=revert_sha,
                    detail="Post-merge health check failed; automatically reverted merge commit.",
                )

        return WorktreeMergeResult(
            merged=True,
            rolled_back=False,
            merge_commit_sha=merge_sha,
            detail=f"Merged {session.branch_name} cleanly ({merge_sha[:8]}).",
        )

    def remove_worktree(
        self,
        session: WorktreeSession,
        *,
        force: bool = True,
        delete_branch: bool = True,
    ) -> bool:
        """Remove an isolated worktree directory and optional branch cleanly."""
        args = ["worktree", "remove"]
        if force:
            args.append("--force")
        args.append(session.worktree_path)
        _run_git(self._repo_root, args)
        wt = Path(session.worktree_path)
        if wt.exists():
            try:
                shutil.rmtree(wt)
            except OSError as exc:
                logger.warning("Worktree folder '%s' still locked on disk: %s", wt, exc)
                return False
        _run_git(self._repo_root, ["worktree", "prune"])
        if delete_branch:
            _run_git(self._repo_root, ["branch", "-D", session.branch_name])
        return True

    def cleanup_orphan_worktrees(self, active_keys: Iterable[tuple[str, str]] = ()) -> list[str]:
        """Remove any leftover worktree directories under ``worktrees_root`` not in ``active_keys``."""
        active = {(t, s) for t, s in active_keys}
        removed: list[str] = []
        if not self._worktrees_root.is_dir():
            return removed
        for task_dir in sorted(self._worktrees_root.iterdir()):
            if not task_dir.is_dir():
                continue
            for step_dir in sorted(task_dir.iterdir()):
                if not step_dir.is_dir():
                    continue
                key = (task_dir.name, step_dir.name)
                if key in active:
                    continue
                sess = WorktreeSession(
                    task_id=task_dir.name,
                    step_id=step_dir.name,
                    branch_name=f"ai-village/task-{task_dir.name}-{step_dir.name}",
                    worktree_path=str(step_dir.resolve()),
                    base_commit_sha="HEAD",
                )
                if self.remove_worktree(sess, force=True, delete_branch=True):
                    removed.append(f"{task_dir.name}/{step_dir.name}")
            if task_dir.is_dir() and not any(task_dir.iterdir()):
                try:
                    task_dir.rmdir()
                except OSError:
                    pass
        return removed
