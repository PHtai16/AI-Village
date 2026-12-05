"""Role-scoped Antigravity skill/plugin bridge and workspace slot preparation."""

from __future__ import annotations

from functools import lru_cache
import json
import logging
from pathlib import Path
import shutil
from typing import Any, Sequence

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
    deny_rules: list[str] = Field(default_factory=list)
    binding: RoleSkillBinding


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


class AntigravitySkillBridge:
    """Projects role-matched Antigravity host skills into isolated slots with MCP deny governance."""

    def __init__(
        self,
        *,
        host_skill_roots: Sequence[Path] | None = None,
        profiles: dict[str, Any] | None = None,
    ) -> None:
        self._skill_roots = (
            [Path(r) for r in host_skill_roots]
            if host_skill_roots is not None
            else _default_host_skill_roots()
        )
        self._profiles = profiles if profiles is not None else _load_profiles()

    def _find_skill_dir(self, skill_name: str) -> Path | None:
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
    ) -> RoleSkillBinding:
        """Resolve role-scoped safe skills and sensitive MCP deny rules for an agent."""
        dept = (department or "").strip().lower()
        if not dept:
            prefix = agent_id.split(".", 1)[0].strip().lower()
            dept = "orchestration" if prefix == "core" else prefix

        dept_map = self._profiles.get("departments", {})
        profile = dept_map.get(dept, {})
        safe_skills = list(profile.get("safe_skills", []))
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
        )

        projected: list[str] = []
        for skill_name, src_dir in binding.resolved_skill_dirs.items():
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
            deny_rules=merged_rules,
            binding=binding,
        )


__all__ = [
    "AntigravitySkillBridge",
    "PreparedSlotContext",
    "RoleSkillBinding",
    "SENSITIVE_MCP_DENY_RULES",
    "SENSITIVE_MCP_SERVERS",
    "load_r1_specialist_manifests",
    "mcp_deny_rule",
]
