"""Role-scoped Antigravity skill/plugin bridge and workspace slot preparation."""

from __future__ import annotations

from functools import lru_cache
import json
import logging
from pathlib import Path
import re
import shutil
from typing import Any, Callable, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)

_PACKAGE_DIR = Path(__file__).resolve().parent
_PROFILES_PATH = _PACKAGE_DIR / "role_skill_profiles.json"
_ROSTER_PATH = _PACKAGE_DIR / "specialist_roster_r1.json"

SENSITIVE_MCP_SERVERS: tuple[str, ...] = (
    "computer-control",
    "desktop-commander",
    "figma_figma",
    "canva_canva",
    "invideo_invideo",
    "kling-ai_kling-ai",
    "gsheets",
    "atlassian-twg-cli",
)


def mcp_deny_rule(server_name: str) -> str:
    """Return Antigravity permission rule blocking all tools of a single MCP server."""
    cleaned = server_name.strip()
    return f"mcp({cleaned}/*)"


SENSITIVE_MCP_DENY_RULES: tuple[str, ...] = tuple(mcp_deny_rule(name) for name in SENSITIVE_MCP_SERVERS)


class RoleSkillBinding(BaseModel):
    """Resolved safe skill set and MCP governance posture for an AI Village agent role."""

    model_config = ConfigDict(extra="forbid")

    agent_id: str
    department: str
    safe_skills: list[str] = Field(default_factory=list)
    resolved_skill_dirs: dict[str, Path] = Field(default_factory=dict)
    approved_mcps: list[str] = Field(default_factory=list)
    denied_mcps: list[str] = Field(default_factory=list)
    deny_rules: list[str] = Field(default_factory=list)


class PreparedSlotContext(BaseModel):
    """Filesystem & permission settings prepared inside an isolated slot before ``agy`` launch."""

    model_config = ConfigDict(extra="forbid")

    slot_dir: Path
    skills_dir: Path
    projected_skills: list[str] = Field(default_factory=list)
    eligible_skills_count: int = 0
    deny_rules: list[str] = Field(default_factory=list)
    binding: RoleSkillBinding


def select_skills_for_step(
    candidates: Sequence[str],
    *,
    query_text: str,
    pinned_skills: Sequence[str] = (),
    max_skills: int = 3,
    summaries: Mapping[str, str] | None = None,
) -> list[str]:
    """Select pinned skills plus top relevance-scored candidates capped at ``max_skills``."""
    selected: list[str] = []
    seen: set[str] = set()
    for raw in pinned_skills:
        cleaned = str(raw).strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            selected.append(cleaned)

    if max_skills <= 0 or len(selected) >= max_skills:
        return selected

    q_tokens = set(re.findall(r"[a-z0-9]{2,}", (query_text or "").lower()))
    remaining = [str(c).strip() for c in candidates if str(c).strip() and str(c).strip() not in seen]
    scored: list[tuple[int, int, str]] = []
    for idx, name in enumerate(remaining):
        haystack = f"{name.replace('-', ' ').replace('_', ' ')} {(summaries or {}).get(name, '')}".lower()
        c_tokens = set(re.findall(r"[a-z0-9]{2,}", haystack))
        overlap = len(q_tokens & c_tokens) if q_tokens else 0
        scored.append((-overlap, idx, name))
    scored.sort()

    for _, _, name in scored:
        if len(selected) >= max_skills:
            break
        seen.add(name)
        selected.append(name)
    return selected


@lru_cache(maxsize=1)
def _load_profiles() -> dict[str, Any]:
    with _PROFILES_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def load_r1_specialist_manifests() -> list[dict[str, Any]]:
    """Load the 13 R1 runtime specialist manifest payloads (strictly outside static ``agents/``)."""
    with _ROSTER_PATH.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)
    if not isinstance(payload, list):
        raise ValueError("specialist_roster_r1.json must contain a list of manifest dictionaries.")
    return payload


def _default_host_skill_roots() -> list[Path]:
    home = Path.home()
    return [
        home / ".gemini" / "config" / "skills",
        home / ".agents" / "skills",
    ]


def _default_plugin_skill_roots() -> list[Path]:
    roots: list[Path] = []
    repo_skills = _PACKAGE_DIR.parents[1] / ".agents" / "skills"
    if repo_skills.is_dir():
        roots.append(repo_skills)
    plugins_dir = Path.home() / ".gemini" / "config" / "plugins"
    if plugins_dir.is_dir():
        for plugin_dir in sorted(plugins_dir.iterdir()):
            cand = plugin_dir / "skills"
            if cand.is_dir():
                roots.append(cand)
    return roots


_SAFE_SKILL_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}$")
_SLASH_SKILL_RE = re.compile(r"(?:^|[\s(\[,])/([a-zA-Z0-9][a-zA-Z0-9_-]{1,63})(?=$|[\s.,;:!?)\]])")


def extract_slash_skill_names(text: str) -> list[str]:
    """Extract safe ``/skill-name`` tokens from prompt text without matching URLs or file paths."""
    found: list[str] = []
    for match in _SLASH_SKILL_RE.finditer(text or ""):
        name = match.group(1).strip()
        if _SAFE_SKILL_NAME_RE.fullmatch(name) and name not in found:
            found.append(name)
    return found


def _read_skill_summary(skill_md: Path, fallback_name: str) -> tuple[str, str]:
    """Read skill name and short description from optional YAML frontmatter or first text line."""
    try:
        raw = skill_md.read_bytes()[:4096].decode("utf-8", errors="replace")
    except OSError:
        return fallback_name, ""
    lines = raw.splitlines()
    name = fallback_name
    desc = ""
    if lines and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            ln = lines[idx].strip()
            if ln == "---":
                break
            lower = ln.lower()
            if lower.startswith("name:"):
                val = ln.split(":", 1)[1].strip().strip("\"'")
                if val:
                    name = val[:80]
            elif lower.startswith("description:"):
                val = ln.split(":", 1)[1].strip().strip("\"'")
                if val:
                    desc = " ".join(val.split())[:220]
    if not desc:
        for ln in lines:
            cleaned = ln.strip().lstrip("#").strip()
            if cleaned and cleaned != "---":
                desc = " ".join(cleaned.split())[:220]
                break
    return name, desc


class AntigravitySkillBridge:
    """Projects role-matched Antigravity host skills into isolated slots with MCP deny governance."""

    def __init__(
        self,
        *,
        host_skill_roots: Sequence[Path] | None = None,
        profiles: dict[str, Any] | None = None,
        approved_skill_lister: Callable[[], list[dict[str, str]]] | None = None,
        approved_skill_locator: Callable[[str], Path | None] | None = None,
    ) -> None:
        if host_skill_roots is not None:
            raw_roots = [Path(r) for r in host_skill_roots]
        else:
            raw_roots = [*_default_host_skill_roots(), *_default_plugin_skill_roots()]
        deduped: list[Path] = []
        seen_resolved: set[Path] = set()
        for root in raw_roots:
            resolved = root.expanduser()
            if resolved not in seen_resolved:
                seen_resolved.add(resolved)
                deduped.append(resolved)
        self._skill_roots = deduped
        self._profiles = profiles if profiles is not None else _load_profiles()
        self._approved_skill_lister = approved_skill_lister
        self._approved_skill_locator = approved_skill_locator

    def list_available_skills(self, query: str = "", *, limit: int = 120) -> list[dict[str, str]]:
        """Discover approved AI-Village skills first, then workspace/host skills sorted by ``id``."""
        repo_skills_root = (_PACKAGE_DIR.parents[1] / ".agents" / "skills").resolve()
        catalog: dict[str, dict[str, str]] = {}
        if self._approved_skill_lister is not None:
            try:
                for entry in self._approved_skill_lister():
                    sid = str(entry.get("id") or "").strip()
                    if sid and _SAFE_SKILL_NAME_RE.fullmatch(sid) and sid not in catalog:
                        catalog[sid] = {
                            "id": sid,
                            "name": str(entry.get("name") or sid),
                            "description": str(entry.get("description") or ""),
                            "source": "village_approved",
                        }
            except Exception:
                pass
        for root in self._skill_roots:
            if not root.is_dir():
                continue
            try:
                source_kind = "workspace" if root.resolve() == repo_skills_root else "host"
                entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
            except OSError:
                continue
            for entry in entries:
                skill_id = entry.name
                if skill_id in catalog or not _SAFE_SKILL_NAME_RE.fullmatch(skill_id):
                    continue
                skill_md = entry / "SKILL.md"
                if not entry.is_dir() or not skill_md.is_file():
                    continue
                display_name, desc = _read_skill_summary(skill_md, skill_id)
                catalog[skill_id] = {
                    "id": skill_id,
                    "name": display_name,
                    "description": desc,
                    "source": source_kind,
                }

        q_lower = " ".join((query or "").lower().split())
        items = sorted(catalog.values(), key=lambda item: item["id"].lower())
        if q_lower:
            items = [
                it
                for it in items
                if q_lower in it["id"].lower()
                or q_lower in it["name"].lower()
                or q_lower in it["description"].lower()
            ]
        return items[: max(1, limit)]

    def _find_skill_dir(self, skill_name: str) -> Path | None:
        if self._approved_skill_locator is not None:
            try:
                approved_dir = self._approved_skill_locator(skill_name)
                if approved_dir is not None and approved_dir.is_dir() and (approved_dir / "SKILL.md").is_file():
                    return approved_dir
            except Exception:
                pass
        for root in self._skill_roots:
            candidate = root / skill_name
            if candidate.is_dir() and (candidate / "SKILL.md").is_file():
                return candidate
        return None

    def resolve_role_binding(
        self,
        *,
        agent_id: str,
        department: str | None = None,
        approved_mcps: Sequence[str] = (),
        extra_skills: Sequence[str] = (),
    ) -> RoleSkillBinding:
        """Resolve role-scoped safe skills and sensitive MCP deny rules for an agent."""
        dept = (department or "").strip().lower()
        if not dept:
            prefix = agent_id.split(".", 1)[0].strip().lower()
            dept = "orchestration" if prefix == "core" else prefix

        dept_map = self._profiles.get("departments", {})
        profile = dept_map.get(dept, {})
        safe_skills = list(profile.get("safe_skills", []))
        for raw_sk in extra_skills:
            cleaned = str(raw_sk).strip()
            if _SAFE_SKILL_NAME_RE.fullmatch(cleaned) and cleaned not in safe_skills:
                safe_skills.append(cleaned)
        resolved_dirs: dict[str, Path] = {}
        for name in safe_skills:
            found = self._find_skill_dir(name)
            if found is not None:
                resolved_dirs[name] = found

        sensitive_servers = list(self._profiles.get("sensitive_mcp_servers", SENSITIVE_MCP_SERVERS))
        approved_set = {m.strip() for m in approved_mcps if m and m.strip()}
        denied_mcps = [srv for srv in sensitive_servers if srv not in approved_set]
        deny_rules = [mcp_deny_rule(srv) for srv in denied_mcps]

        return RoleSkillBinding(
            agent_id=agent_id,
            department=dept,
            safe_skills=safe_skills,
            resolved_skill_dirs=resolved_dirs,
            approved_mcps=sorted(approved_set),
            denied_mcps=denied_mcps,
            deny_rules=deny_rules,
        )

    def prepare_slot_workspace(
        self,
        slot_dir: Path,
        *,
        agent_id: str,
        department: str | None = None,
        approved_mcps: Sequence[str] = (),
        extra_deny_rules: Sequence[str] = (),
        extra_skills: Sequence[str] = (),
        query_text: str | None = None,
        pinned_skills: Sequence[str] = (),
        max_skills: int | None = None,
    ) -> PreparedSlotContext:
        """Prepare ``slot_dir/.agents/skills/`` for a role without touching host ``.gemini/`` or ``.git/``."""
        target_slot = Path(slot_dir)
        target_slot.mkdir(parents=True, exist_ok=True)
        skills_dir = target_slot / ".agents" / "skills"
        skills_dir.mkdir(parents=True, exist_ok=True)

        binding = self.resolve_role_binding(
            agent_id=agent_id,
            department=department,
            approved_mcps=approved_mcps,
            extra_skills=extra_skills,
        )
        eligible_count = len(binding.resolved_skill_dirs)
        target_dirs = binding.resolved_skill_dirs
        if max_skills is not None and query_text is not None:
            summaries = {
                name: _read_skill_summary(src_dir / "SKILL.md", name)[1]
                for name, src_dir in target_dirs.items()
            }
            chosen = select_skills_for_step(
                list(target_dirs.keys()),
                query_text=query_text,
                pinned_skills=pinned_skills or extra_skills,
                max_skills=max_skills,
                summaries=summaries,
            )
            target_dirs = {name: target_dirs[name] for name in chosen if name in target_dirs}

        projected: list[str] = []
        for skill_name, src_dir in target_dirs.items():
            dest_dir = skills_dir / skill_name
            skill_md = src_dir / "SKILL.md"
            try:
                if skill_md.is_file():
                    dest_dir.mkdir(parents=True, exist_ok=True)
                    dest_skill_md = dest_dir / "SKILL.md"
                    if not dest_skill_md.exists():
                        shutil.copy2(skill_md, dest_skill_md)
                elif not dest_dir.exists():
                    shutil.copytree(
                        src_dir,
                        dest_dir,
                        dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests", ".git"),
                    )
            except OSError as exc:
                logger.warning(
                    "Skipping skill projection '%s' into %s: %s",
                    skill_name,
                    dest_dir,
                    exc,
                )
                continue
            projected.append(skill_name)

        merged_rules: list[str] = []
        seen: set[str] = set()
        for rule in [*binding.deny_rules, *extra_deny_rules]:
            cleaned = rule.strip()
            if cleaned and cleaned not in seen:
                seen.add(cleaned)
                merged_rules.append(cleaned)

        return PreparedSlotContext(
            slot_dir=target_slot,
            skills_dir=skills_dir,
            projected_skills=projected,
            eligible_skills_count=eligible_count,
            deny_rules=merged_rules,
            binding=binding,
        )


__all__ = [
    "AntigravitySkillBridge",
    "PreparedSlotContext",
    "RoleSkillBinding",
    "SENSITIVE_MCP_DENY_RULES",
    "SENSITIVE_MCP_SERVERS",
    "extract_slash_skill_names",
    "load_r1_specialist_manifests",
    "mcp_deny_rule",
    "select_skills_for_step",
]
