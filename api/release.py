"""Phase 17 / P17.04 Deterministic Release Packager, Source Hash Manifest, and Integrity Verifier."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import re
import subprocess
import sys
from typing import Sequence
import zipfile

from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[1]

_FIXED_ZIP_TIME: tuple[int, int, int, int, int, int] = (2026, 1, 1, 0, 0, 0)
_EXCLUDED_PATTERNS: tuple[str, ...] = (
    ".env",
    ".env.* (except .env.example)",
    ".runtime/**",
    "workspace/** (except workspace/.gitkeep)",
    "output/** (except output/.gitkeep)",
    "dist/**",
    "build/**",
    "**/node_modules/**",
    "**/__pycache__/**",
    "*.db",
    "*.sqlite",
    "*.sqlite3",
    "*.zip",
    "*.pyc",
)
_RAW_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("GOOGLE_API_KEY", re.compile(r"AIza[0-9A-Za-z\-_]{35}")),
    ("OPENAI_OR_PREFIXED_KEY", re.compile(r"\bsk-[0-9A-Za-z]{20,}\b")),
    ("GITHUB_TOKEN", re.compile(r"\bghp_[0-9A-Za-z]{36}\b")),
    ("PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)


class ReleaseSecurityError(ValueError):
    """Raised fail-closed when non-test release source content matches a raw credential pattern."""


class ReleaseFileHash(BaseModel):
    """SHA-256 and byte size record for one included release source file."""

    model_config = ConfigDict(extra="forbid")

    path: str
    sha256: str = Field(min_length=64, max_length=64)
    byte_size: int = Field(ge=0)


class ReleaseManifest(BaseModel):
    """Deterministic signed inventory and checksums for an AI Village release package."""

    model_config = ConfigDict(extra="forbid")

    project: str
    version: str
    commit_sha: str
    short_sha: str
    branch: str
    dirty: bool
    generated_at: str
    file_count: int = Field(ge=0)
    total_bytes: int = Field(ge=0)
    source_tree_sha256: str = Field(min_length=64, max_length=64)
    archive_filename: str
    archive_sha256: str = Field(min_length=64, max_length=64)
    archive_bytes: int = Field(ge=0)
    secret_scan_scope: str
    excluded_patterns: list[str] = Field(default_factory=list)
    files: list[ReleaseFileHash] = Field(default_factory=list)


class ReleaseBuildOutcome(BaseModel):
    """Result returned after building and optionally verifying a release package."""

    model_config = ConfigDict(extra="forbid")

    manifest: ReleaseManifest
    archive_path: str
    manifest_path: str
    sha256_path: str
    verified: bool | None = None
    verify_errors: list[str] = Field(default_factory=list)


def is_excluded_release_path(rel_posix: str) -> bool:
    """Return True when ``rel_posix`` belongs to runtime/secret/build paths excluded from release."""
    norm = rel_posix.strip().lstrip("./").replace("\\", "/")
    if not norm:
        return True
    parts = norm.split("/")
    filename = parts[-1]

    if ".git" in parts or "__pycache__" in parts or "node_modules" in parts:
        return True
    if parts[0] in {".runtime", "dist", "build"}:
        return True
    if "dist" in parts and len(parts) >= 2 and parts[0] == "ui":
        return True
    if parts[0] == "workspace" and norm != "workspace/.gitkeep":
        return True
    if parts[0] == "output" and norm != "output/.gitkeep":
        return True
    if filename == ".env" or (filename.startswith(".env.") and filename != ".env.example"):
        return True
    if norm.lower().endswith((".db", ".sqlite", ".sqlite3", ".zip", ".pyc", ".pyo")):
        return True
    return False


def _sha256_bytes(data: bytes) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of ``data``."""
    return hashlib.sha256(data).hexdigest()


def compute_source_tree_sha256(files: Sequence[ReleaseFileHash]) -> str:
    """Compute deterministic aggregate SHA-256 over sorted ``<sha256>  <path>`` entries."""
    lines = "".join(f"{item.sha256}  {item.path}\n" for item in sorted(files, key=lambda x: x.path))
    return _sha256_bytes(lines.encode("utf-8"))


def _scan_for_raw_secrets(rel_posix: str, raw_bytes: bytes) -> None:
    """Fail closed if a non-test UTF-8 release file embeds a literal API key or private key."""
    if rel_posix.startswith("tests/"):
        return
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return
    for label, pattern in _RAW_SECRET_PATTERNS:
        if pattern.search(text):
            raise ReleaseSecurityError(
                f"Refusing release package: detected raw secret pattern '{label}' in '{rel_posix}'."
            )


def _git_output(repo_root: Path, args: Sequence[str], *, default: str = "unknown") -> str:
    """Run a read-only git command inside ``repo_root`` returning stripped stdout or ``default``."""
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:
        return default
    if proc.returncode != 0:
        return default
    return proc.stdout.strip() or default


def _collect_tracked_release_files(repo_root: Path) -> list[str]:
    """List sorted Git-tracked repository-relative POSIX paths allowed in the release archive."""
    proc = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=str(repo_root),
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="replace")
        raise RuntimeError(f"git ls-files failed in '{repo_root}': {stderr}")
    raw_entries = proc.stdout.decode("utf-8", errors="surrogateescape").split("\0")
    selected = [
        entry
        for entry in raw_entries
        if entry and not is_excluded_release_path(entry) and (repo_root / entry).is_file()
    ]
    return sorted(set(selected))


def build_release_package(
    *,
    repo_root: Path = REPO_ROOT,
    output_dir: Path | None = None,
    version: str = "0.17.0",
    verify_after: bool = True,
) -> ReleaseBuildOutcome:
    """Create a deterministic ZIP release archive, SHA-256 checksum file, and JSON manifest."""
    resolved_root = repo_root.resolve()
    resolved_out = (output_dir or (resolved_root / ".runtime" / "releases")).resolve()
    resolved_out.mkdir(parents=True, exist_ok=True)

    commit_sha = _git_output(resolved_root, ["rev-parse", "HEAD"], default="0" * 40)
    short_sha = commit_sha[:7]
    branch = _git_output(resolved_root, ["rev-parse", "--abbrev-ref", "HEAD"], default="detached")
    status_porcelain = _git_output(resolved_root, ["status", "--porcelain"], default="")
    dirty = bool(status_porcelain and status_porcelain != "unknown")
    generated_at = datetime.now(timezone.utc).isoformat()

    tracked_paths = _collect_tracked_release_files(resolved_root)
    file_hashes: list[ReleaseFileHash] = []
    archive_filename = f"ai-village-v{version}-{short_sha}.zip"
    archive_path = resolved_out / archive_filename
    manifest_path = resolved_out / f"ai-village-v{version}-{short_sha}.manifest.json"
    sha256_path = resolved_out / f"ai-village-v{version}-{short_sha}.sha256"

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_posix in tracked_paths:
            raw_bytes = (resolved_root / rel_posix).read_bytes()
            _scan_for_raw_secrets(rel_posix, raw_bytes)
            digest = _sha256_bytes(raw_bytes)
            file_hashes.append(ReleaseFileHash(path=rel_posix, sha256=digest, byte_size=len(raw_bytes)))

            zinfo = zipfile.ZipInfo(filename=rel_posix, date_time=_FIXED_ZIP_TIME)
            zinfo.compress_type = zipfile.ZIP_DEFLATED
            zinfo.external_attr = 0o644 << 16
            zf.writestr(zinfo, raw_bytes)

    archive_bytes_raw = archive_path.read_bytes()
    archive_sha256 = _sha256_bytes(archive_bytes_raw)
    source_tree_sha256 = compute_source_tree_sha256(file_hashes)

    manifest = ReleaseManifest(
        project="ai-village",
        version=version,
        commit_sha=commit_sha,
        short_sha=short_sha,
        branch=branch,
        dirty=dirty,
        generated_at=generated_at,
        file_count=len(file_hashes),
        total_bytes=sum(item.byte_size for item in file_hashes),
        source_tree_sha256=source_tree_sha256,
        archive_filename=archive_filename,
        archive_sha256=archive_sha256,
        archive_bytes=len(archive_bytes_raw),
        secret_scan_scope="all included UTF-8 text files excluding tests/",
        excluded_patterns=list(_EXCLUDED_PATTERNS),
        files=file_hashes,
    )

    manifest_path.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2) + "\n", encoding="utf-8")
    sha256_lines = (
        f"{archive_sha256}  {archive_filename}\n"
        f"{source_tree_sha256}  source-tree\n"
    )
    sha256_path.write_text(sha256_lines, encoding="utf-8")

    verified: bool | None = None
    verify_errors: list[str] = []
    if verify_after:
        verified, verify_errors = verify_release_package(archive_path, manifest_path)

    return ReleaseBuildOutcome(
        manifest=manifest,
        archive_path=str(archive_path),
        manifest_path=str(manifest_path),
        sha256_path=str(sha256_path),
        verified=verified,
        verify_errors=verify_errors,
    )


def verify_release_package(archive_path: Path, manifest_path: Path) -> tuple[bool, list[str]]:
    """Verify archive SHA-256, source-tree SHA-256, member inventory, and every file digest."""
    errors: list[str] = []
    if not archive_path.is_file():
        return False, [f"Missing archive file: {archive_path}"]
    if not manifest_path.is_file():
        return False, [f"Missing manifest file: {manifest_path}"]

    manifest = ReleaseManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    archive_bytes_raw = archive_path.read_bytes()
    actual_archive_sha = _sha256_bytes(archive_bytes_raw)
    if actual_archive_sha != manifest.archive_sha256:
        errors.append(
            f"Archive SHA-256 mismatch: expected {manifest.archive_sha256}, found {actual_archive_sha}."
        )
    if len(archive_bytes_raw) != manifest.archive_bytes:
        errors.append(
            f"Archive byte size mismatch: expected {manifest.archive_bytes}, found {len(archive_bytes_raw)}."
        )

    expected_tree_sha = compute_source_tree_sha256(manifest.files)
    if expected_tree_sha != manifest.source_tree_sha256:
        errors.append(
            f"Source-tree SHA-256 mismatch: expected {manifest.source_tree_sha256}, found {expected_tree_sha}."
        )

    expected_map = {item.path: item for item in manifest.files}
    with zipfile.ZipFile(archive_path, "r") as zf:
        archive_names = sorted(zf.namelist())
        expected_names = sorted(expected_map.keys())
        if archive_names != expected_names:
            missing = sorted(set(expected_names) - set(archive_names))
            extra = sorted(set(archive_names) - set(expected_names))
            errors.append(f"Archive member mismatch: missing={missing[:5]}, extra={extra[:5]}.")
        for name in archive_names:
            item = expected_map.get(name)
            if item is None:
                continue
            member_bytes = zf.read(name)
            actual_hash = _sha256_bytes(member_bytes)
            if actual_hash != item.sha256 or len(member_bytes) != item.byte_size:
                errors.append(
                    f"Member digest/size mismatch for '{name}': expected {item.sha256} ({item.byte_size}B), "
                    f"got {actual_hash} ({len(member_bytes)}B)."
                )

    return len(errors) == 0, errors


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for ``python -m api.release``."""
    parser = argparse.ArgumentParser(
        prog="ai-village-release",
        description="Build or verify deterministic AI Village release packages and SHA-256 manifests.",
    )
    parser.add_argument("--repo-root", default=str(REPO_ROOT), help="Repository root directory.")
    parser.add_argument(
        "--output-dir",
        default=".runtime/releases",
        help="Destination directory for .zip, .manifest.json, and .sha256 (default: .runtime/releases).",
    )
    parser.add_argument("--version", default="0.17.0", help="Release version label (default: 0.17.0).")
    parser.add_argument(
        "--verify-after",
        action="store_true",
        help="Verify the created archive against its manifest immediately after build.",
    )
    parser.add_argument(
        "--verify",
        nargs=2,
        metavar=("ARCHIVE_ZIP", "MANIFEST_JSON"),
        help="Verify an existing release archive against its manifest JSON and exit.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for creating or verifying an AI Village release package."""
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    if args.verify:
        arch = Path(args.verify[0]).resolve()
        man = Path(args.verify[1]).resolve()
        ok, errs = verify_release_package(arch, man)
        if args.json:
            sys.stdout.write(json.dumps({"verified": ok, "errors": errs}, indent=2) + "\n")
        else:
            sys.stdout.write(
                f"Release verify: {'PASS' if ok else 'FAIL'}\n"
                + ("\n".join(f"  - {e}" for e in errs) + "\n" if errs else "")
            )
        return 0 if ok else 1

    repo_root = Path(args.repo_root).resolve()
    out_dir = Path(args.output_dir)
    if not out_dir.is_absolute():
        out_dir = repo_root / out_dir

    outcome = build_release_package(
        repo_root=repo_root,
        output_dir=out_dir,
        version=args.version,
        verify_after=args.verify_after,
    )
    if args.json:
        sys.stdout.write(outcome.model_dump_json(indent=2) + "\n")
    else:
        m = outcome.manifest
        sys.stdout.write(
            f"Built {m.archive_filename} ({m.file_count} files, {m.archive_bytes} bytes)\n"
            f"Commit: {m.commit_sha} (dirty={m.dirty})\n"
            f"Source tree SHA-256: {m.source_tree_sha256}\n"
            f"Archive SHA-256:     {m.archive_sha256}\n"
        )
        if outcome.verified is not None:
            sys.stdout.write(f"Verified: {'PASS' if outcome.verified else 'FAIL'}\n")
    if outcome.verified is False:
        return 1
    return 0


__all__ = [
    "ReleaseBuildOutcome",
    "ReleaseFileHash",
    "ReleaseManifest",
    "ReleaseSecurityError",
    "build_parser",
    "build_release_package",
    "compute_source_tree_sha256",
    "is_excluded_release_path",
    "main",
    "verify_release_package",
]


if __name__ == "__main__":
    raise SystemExit(main())
