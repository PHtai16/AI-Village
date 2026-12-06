"""Phase 17 / P17.01 One-Command Local Launcher and Dependency Doctor."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import importlib.util
import json
import logging
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import threading
from typing import Any, Callable, Literal, MutableMapping, Sequence
import webbrowser

from pydantic import BaseModel, ConfigDict, Field

from engines.antigravity.adapter import AntigravityAdapter
from storage.db import get_schema_version, sqlite_connection
from storage.repositories.cleanup_repo import backup_sqlite_hot

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[1]

_REQUIRED_PYTHON = (3, 11)
_REQUIRED_PACKAGES: tuple[tuple[str, str], ...] = (
    ("pydantic", "pydantic>=2.0"),
    ("yaml", "PyYAML>=6.0"),
    ("fastapi", "fastapi>=0.115"),
    ("uvicorn", "uvicorn>=0.30"),
    ("httpx", "httpx>=0.27"),
)
_OPTIONAL_PACKAGES: tuple[tuple[str, str], ...] = (
    ("docx", "python-docx>=1.1"),
    ("openpyxl", "openpyxl>=3.1"),
    ("pypdf", "pypdf>=5.0"),
    ("playwright", "playwright>=1.48"),
    ("mcp", "mcp>=1.6"),
)


class DependencyCheckItem(BaseModel):
    """Structured result for one local environment preflight check."""

    model_config = ConfigDict(extra="forbid")

    name: str
    category: Literal["python", "dependency", "manifest", "storage", "ui", "engine", "network", "config"]
    status: Literal["PASS", "WARN", "FAIL"]
    required: bool
    detail: str
    remediation: str | None = None


class DoctorReport(BaseModel):
    """Aggregated dependency and readiness report for local AI Village execution."""

    model_config = ConfigDict(extra="forbid")

    ok: bool
    python_version: str
    repo_root: str
    host: str
    port: int = Field(ge=1, le=65535)
    checks: list[DependencyCheckItem] = Field(default_factory=list)
    summary: dict[str, int] = Field(default_factory=dict)


def _default_import_checker(module_name: str) -> bool:
    """Return True if ``module_name`` can be located in the active Python environment."""
    return importlib.util.find_spec(module_name) is not None


_ENV_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
_SAFE_BARE_ENV_VAL_RE = re.compile(r"^[A-Za-z0-9._:/+=-]+$")


def _strip_matching_quotes(value: str) -> str:
    """Strip matching outer single or double quotes from a dotenv value."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _format_dotenv_line(key: str, value: str) -> str:
    """Format one KEY=VALUE line safely without multiline injection."""
    if not _ENV_KEY_RE.fullmatch(key):
        raise ValueError("env_var_name must match ^[A-Z][A-Z0-9_]{2,63}$.")
    if any(ch in value for ch in ("\r", "\n", "\x00")):
        raise ValueError("Secret value must be single-line without CR/LF or null characters.")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Secret value must not be empty.")
    if _SAFE_BARE_ENV_VAL_RE.fullmatch(cleaned):
        return f"{key}={cleaned}"
    if '"' not in cleaned:
        return f'{key}="{cleaned}"'
    if "'" not in cleaned:
        return f"{key}='{cleaned}'"
    raise ValueError("Secret value cannot contain both single and double quotes.")


def upsert_dotenv_secret(env_path: Path, key: str, value: str) -> None:
    """Atomically insert or update a single KEY=VALUE secret line in ``env_path`` without logging it."""
    formatted_line = _format_dotenv_line(key.strip(), value)
    env_path.parent.mkdir(parents=True, exist_ok=True)
    existing_lines: list[str] = []
    if env_path.is_file():
        existing_lines = env_path.read_text(encoding="utf-8").splitlines()

    new_lines: list[str] = []
    replaced = False
    target_key = key.strip()
    for raw_line in existing_lines:
        stripped = raw_line.strip()
        if stripped and not stripped.startswith("#"):
            candidate = stripped[len("export ") :].strip() if stripped.startswith("export ") else stripped
            if "=" in candidate:
                existing_key = candidate.split("=", 1)[0].strip()
                if existing_key == target_key:
                    if not replaced:
                        new_lines.append(formatted_line)
                        replaced = True
                    continue
        new_lines.append(raw_line)
    if not replaced:
        new_lines.append(formatted_line)

    payload = "\n".join(new_lines) + "\n"
    tmp_path = env_path.with_name(f".{env_path.name}.tmp-{os.getpid()}")
    try:
        with tmp_path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(payload)
        os.replace(tmp_path, env_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def load_dotenv_safe(
    env_path: Path,
    *,
    environ: MutableMapping[str, str] | None = None,
) -> list[str]:
    """Load missing non-empty KEY=VALUE entries from ``env_path`` without exposing secrets.

    Existing non-empty keys in ``environ`` are never overwritten.
    """
    if not env_path.is_file():
        return []

    target = os.environ if environ is None else environ
    loaded_keys: list[str] = []
    with env_path.open("r", encoding="utf-8") as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export ") :].strip()
            if "=" not in line:
                logger.warning("Ignoring malformed .env line %d in %s.", line_no, env_path)
                continue
            key_raw, val_raw = line.split("=", 1)
            key = key_raw.strip()
            if not key:
                continue
            val = _strip_matching_quotes(val_raw.strip())
            if not val.strip():
                continue
            if target.get(key, "").strip():
                continue
            target[key] = val
            loaded_keys.append(key)
    return loaded_keys


def is_port_available(host: str, port: int) -> bool:
    """Check whether TCP ``host:port`` is currently available for local binding."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def _probe_runtime_storage(db_path: Path) -> DependencyCheckItem:
    """Verify runtime directory writability and existing SQLite schema accessibility."""
    runtime_dir = db_path.parent
    probe_file = runtime_dir / ".launcher_write_probe"
    try:
        runtime_dir.mkdir(parents=True, exist_ok=True)
        probe_file.write_text("ok", encoding="utf-8")
        probe_file.unlink(missing_ok=True)
    except OSError as exc:
        return DependencyCheckItem(
            name="runtime_storage",
            category="storage",
            status="FAIL",
            required=True,
            detail=f"Runtime directory '{runtime_dir}' is not writable: {exc}",
            remediation="Ensure write permissions for AI_VILLAGE_RUNTIME_DIR and AI_VILLAGE_DB_PATH.",
        )

    if db_path.is_file():
        try:
            with sqlite_connection(db_path) as conn:
                version = get_schema_version(conn)
            detail = f"SQLite DB readable at '{db_path}' (schema v{version})."
        except Exception as exc:
            return DependencyCheckItem(
                name="runtime_storage",
                category="storage",
                status="FAIL",
                required=True,
                detail=f"SQLite DB at '{db_path}' failed integrity probe: {exc}",
                remediation="Inspect database permissions or restore from backup before launching.",
            )
    else:
        detail = f"Runtime directory '{runtime_dir}' writable (DB will initialize on startup)."

    return DependencyCheckItem(
        name="runtime_storage",
        category="storage",
        status="PASS",
        required=True,
        detail=detail,
    )


def _check_manifests(repo_root: Path) -> DependencyCheckItem:
    """Verify Master, 9 department manifests, and role worker manifests exist on disk."""
    agents_dir = repo_root / "agents"
    master_manifest = agents_dir / "master" / "agent.yaml"
    dept_manifests = sorted((agents_dir / "departments").glob("*/department.yaml"))
    role_manifests = sorted((agents_dir / "roles").glob("*/agent.yaml"))
    if not master_manifest.is_file() or len(dept_manifests) < 9 or not role_manifests:
        return DependencyCheckItem(
            name="agent_manifests",
            category="manifest",
            status="FAIL",
            required=True,
            detail=(
                f"Manifest check failed: master={master_manifest.is_file()}, "
                f"departments={len(dept_manifests)}/9, roles={len(role_manifests)}."
            ),
            remediation="Run from the AI-Village repository root or restore agents/ manifests.",
        )
    return DependencyCheckItem(
        name="agent_manifests",
        category="manifest",
        status="PASS",
        required=True,
        detail=f"Master + {len(dept_manifests)} departments + {len(role_manifests)} role manifests present.",
    )


def _probe_cli_engine() -> DependencyCheckItem:
    """Probe the local Antigravity CLI availability without mutating state."""
    try:
        caps = AntigravityAdapter().probe(timeout_seconds=8)
    except Exception as exc:
        return DependencyCheckItem(
            name="antigravity_cli",
            category="engine",
            status="WARN",
            required=False,
            detail=f"Antigravity CLI probe failed: {exc}",
            remediation="Configure ANTIGRAVITY_CLI_PATH or add the CLI executable to PATH.",
        )

    if caps.executable_path and caps.error is None:
        return DependencyCheckItem(
            name="antigravity_cli",
            category="engine",
            status="PASS",
            required=False,
            detail=f"CLI ready ({caps.version or 'unknown version'}) at '{caps.executable_path}'.",
        )

    return DependencyCheckItem(
        name="antigravity_cli",
        category="engine",
        status="WARN",
        required=False,
        detail=caps.error or "Antigravity CLI executable not found on PATH.",
        remediation="Install Antigravity CLI, set ANTIGRAVITY_CLI_PATH, or configure a BYOK API connection.",
    )


def run_doctor(
    *,
    repo_root: Path = REPO_ROOT,
    host: str = "127.0.0.1",
    port: int = 8000,
    db_path: Path | None = None,
    check_port: bool = True,
    port_conflict_is_fatal: bool = True,
    check_cli: bool = True,
    import_checker: Callable[[str], bool] | None = None,
    port_checker: Callable[[str, int], bool] | None = None,
) -> DoctorReport:
    """Run local environment, dependency, manifest, UI, and port readiness checks."""
    resolved_root = repo_root.resolve()
    resolved_runtime = Path(os.getenv("AI_VILLAGE_RUNTIME_DIR", str(resolved_root / ".runtime")))
    resolved_db = db_path or Path(os.getenv("AI_VILLAGE_DB_PATH", str(resolved_runtime / "ai_village.db")))
    checker = import_checker or _default_import_checker
    tcp_checker = port_checker or is_port_available

    checks: list[DependencyCheckItem] = []

    py_ok = sys.version_info >= _REQUIRED_PYTHON
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    checks.append(
        DependencyCheckItem(
            name="python_version",
            category="python",
            status="PASS" if py_ok else "FAIL",
            required=True,
            detail=f"Python {py_ver} detected (requires >= {_REQUIRED_PYTHON[0]}.{_REQUIRED_PYTHON[1]}).",
            remediation=None if py_ok else "Install Python 3.11 or newer and recreate your virtual environment.",
        )
    )

    missing_req = [spec for mod, spec in _REQUIRED_PACKAGES if not checker(mod)]
    checks.append(
        DependencyCheckItem(
            name="required_python_packages",
            category="dependency",
            status="PASS" if not missing_req else "FAIL",
            required=True,
            detail=(
                f"All {len(_REQUIRED_PACKAGES)} core packages available."
                if not missing_req
                else f"Missing required packages: {', '.join(missing_req)}."
            ),
            remediation=None if not missing_req else 'Run: python -m pip install -e ".[stage-e,dev]"',
        )
    )

    missing_opt = [spec for mod, spec in _OPTIONAL_PACKAGES if not checker(mod)]
    checks.append(
        DependencyCheckItem(
            name="optional_tool_packages",
            category="dependency",
            status="PASS" if not missing_opt else "WARN",
            required=False,
            detail=(
                f"All {len(_OPTIONAL_PACKAGES)} office/browser/MCP packages available."
                if not missing_opt
                else f"Optional packages missing: {', '.join(missing_opt)}."
            ),
            remediation=None if not missing_opt else 'Install extras with: python -m pip install -e ".[stage-e]"',
        )
    )

    checks.append(_check_manifests(resolved_root))
    checks.append(_probe_runtime_storage(resolved_db))

    ui_index = resolved_root / "ui" / "dist" / "index.html"
    checks.append(
        DependencyCheckItem(
            name="ui_bundle",
            category="ui",
            status="PASS" if ui_index.is_file() else "WARN",
            required=False,
            detail=(
                f"Built Mission Control UI present at '{ui_index}'."
                if ui_index.is_file()
                else "Built UI bundle ui/dist/index.html missing (API runs headless without SPA)."
            ),
            remediation=None if ui_index.is_file() else "Run: npm --prefix ui run build (or pass --build-ui).",
        )
    )

    has_node = shutil.which("node") is not None
    has_npm = shutil.which("npm") is not None
    checks.append(
        DependencyCheckItem(
            name="node_toolchain",
            category="ui",
            status="PASS" if (has_node and has_npm) else "WARN",
            required=False,
            detail=(
                "Node.js and npm found on PATH."
                if (has_node and has_npm)
                else f"Toolchain partial/missing (node={has_node}, npm={has_npm})."
            ),
            remediation=None if (has_node and has_npm) else "Install Node.js LTS to rebuild ui/.",
        )
    )

    env_file = resolved_root / ".env"
    checks.append(
        DependencyCheckItem(
            name="env_file",
            category="config",
            status="PASS" if env_file.is_file() else "WARN",
            required=False,
            detail=(
                f"Local configuration file present at '{env_file}'."
                if env_file.is_file()
                else "No local .env file found; using defaults and process environment."
            ),
            remediation=None if env_file.is_file() else "Copy .env.example to .env to customize local settings.",
        )
    )

    if check_cli:
        checks.append(_probe_cli_engine())

    if check_port:
        port_free = tcp_checker(host, port)
        checks.append(
            DependencyCheckItem(
                name="api_port",
                category="network",
                status="PASS" if port_free else ("FAIL" if port_conflict_is_fatal else "WARN"),
                required=port_conflict_is_fatal,
                detail=(
                    f"TCP {host}:{port} is available."
                    if port_free
                    else f"TCP {host}:{port} is already bound by another process."
                ),
                remediation=None if port_free else "Stop the existing process or pass --port <other_port>.",
            )
        )

    summary = {
        "pass": sum(1 for item in checks if item.status == "PASS"),
        "warn": sum(1 for item in checks if item.status == "WARN"),
        "fail": sum(1 for item in checks if item.status == "FAIL"),
    }
    ok = summary["fail"] == 0
    return DoctorReport(
        ok=ok,
        python_version=py_ver,
        repo_root=str(resolved_root),
        host=host,
        port=port,
        checks=checks,
        summary=summary,
    )


def format_doctor_report(report: DoctorReport) -> str:
    """Format a ``DoctorReport`` into a human-readable diagnostic summary."""
    lines = [
        f"AI Village Doctor ({report.repo_root})",
        f"Target URL: http://{report.host}:{report.port} | Python {report.python_version}",
        "-" * 72,
    ]
    for item in report.checks:
        tag = f"[{item.status:<4}]"
        lines.append(f"{tag} {item.name}: {item.detail}")
        if item.remediation:
            lines.append(f"       Fix: {item.remediation}")
    lines.append("-" * 72)
    lines.append(
        f"Summary: {report.summary.get('pass', 0)} PASS, "
        f"{report.summary.get('warn', 0)} WARN, "
        f"{report.summary.get('fail', 0)} FAIL"
    )
    return "\n".join(lines)


def _build_ui_bundle(repo_root: Path) -> None:
    """Build the Vite React bundle inside ``ui/`` when requested via ``--build-ui``."""
    npm_exe = shutil.which("npm")
    if npm_exe is None:
        raise RuntimeError("Cannot build UI: 'npm' was not found on PATH.")
    proc = subprocess.run(
        [npm_exe, "--prefix", str(repo_root / "ui"), "run", "build"],
        cwd=str(repo_root),
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"UI build failed with exit code {proc.returncode}.")


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for ``python -m api.launcher``."""
    parser = argparse.ArgumentParser(
        prog="ai-village",
        description="AI Village local dependency doctor and Mission Control launcher.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Run dependency & readiness checks without starting the server.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print doctor diagnostics as JSON.",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="Bind host (defaults to AI_VILLAGE_API_HOST or 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Bind TCP port (defaults to AI_VILLAGE_API_PORT or 8000).",
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Optional .env path relative to repo root (default: .env).",
    )
    parser.add_argument(
        "--build-ui",
        action="store_true",
        help="Run 'npm --prefix ui run build' before launching the server.",
    )
    parser.add_argument(
        "--skip-cli-probe",
        action="store_true",
        help="Skip probing local Antigravity CLI availability.",
    )
    parser.add_argument(
        "--open-browser",
        action="store_true",
        help="Open Mission Control in the default web browser after launch.",
    )
    parser.add_argument(
        "--log-level",
        default=os.getenv("AI_VILLAGE_LOG_LEVEL", "info").lower(),
        choices=("critical", "error", "warning", "info", "debug"),
        help="Uvicorn log level (default: info).",
    )
    parser.add_argument(
        "--allow-insecure-lan",
        action="store_true",
        help="Allow binding 0.0.0.0 without AI_VILLAGE_API_TOKEN (unsafe on untrusted networks).",
    )
    return parser


def _run_backup_cli(argv: Sequence[str]) -> int:
    b_parser = argparse.ArgumentParser(prog="ai-village backup", description="Hot SQLite backup utility.")
    b_parser.add_argument("--db-path", default=os.getenv("AI_VILLAGE_DB_PATH", str(REPO_ROOT / ".runtime" / "ai_village.db")))
    b_parser.add_argument("--backup-dir", default=str(REPO_ROOT / ".runtime" / "backups"))
    b_parser.add_argument("--keep", type=int, default=7)
    b_parser.add_argument("--check-only", action="store_true")
    b_parser.add_argument("--json", action="store_true")
    b_args = b_parser.parse_args(list(argv))
    db_p = Path(b_args.db_path)
    if not db_p.is_absolute():
        db_p = REPO_ROOT / db_p
    dir_p = Path(b_args.backup_dir)
    if not dir_p.is_absolute():
        dir_p = REPO_ROOT / dir_p
    try:
        report = backup_sqlite_hot(db_p, dir_p, keep=max(1, b_args.keep), check_only=bool(b_args.check_only))
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run local doctor checks, optional backup subcommand, or launch the Mission Control ASGI server."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if raw_argv and raw_argv[0] == "backup":
        load_dotenv_safe(REPO_ROOT / ".env")
        return _run_backup_cli(raw_argv[1:])

    args = build_parser().parse_args(raw_argv)
    env_path = Path(args.env_file)
    if not env_path.is_absolute():
        env_path = REPO_ROOT / env_path
    loaded_keys = load_dotenv_safe(env_path)
    if loaded_keys:
        logger.info("Loaded %d variable(s) from %s.", len(loaded_keys), env_path)

    host = str(args.host or os.getenv("AI_VILLAGE_API_HOST") or "127.0.0.1")
    port_raw = args.port if args.port is not None else int(os.getenv("AI_VILLAGE_API_PORT") or "8000")

    if host in {"0.0.0.0", "::"} and not os.getenv("AI_VILLAGE_API_TOKEN", "").strip() and not args.allow_insecure_lan:
        sys.stderr.write(
            "ERROR: Refusing to bind 0.0.0.0 without AI_VILLAGE_API_TOKEN set (pass --allow-insecure-lan to override).\n"
        )
        return 2

    if args.build_ui and not args.check_only:
        try:
            _build_ui_bundle(REPO_ROOT)
        except RuntimeError as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            return 1

    report = run_doctor(
        repo_root=REPO_ROOT,
        host=host,
        port=port_raw,
        check_port=True,
        port_conflict_is_fatal=not args.check_only,
        check_cli=not args.skip_cli_probe,
    )

    if args.json:
        sys.stdout.write(report.model_dump_json(indent=2) + "\n")
    else:
        sys.stdout.write(format_doctor_report(report) + "\n")

    if not report.ok:
        return 1
    if args.check_only:
        return 0

    if args.open_browser:
        url = f"http://{host}:{port_raw}/#/home"
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()

    import uvicorn

    uvicorn.run(
        "api.app:create_default_app",
        factory=True,
        host=host,
        port=port_raw,
        log_level=args.log_level,
    )
    return 0


__all__ = [
    "DependencyCheckItem",
    "DoctorReport",
    "backup_sqlite_hot",
    "build_parser",
    "format_doctor_report",
    "is_port_available",
    "load_dotenv_safe",
    "main",
    "run_doctor",
    "upsert_dotenv_secret",
]


if __name__ == "__main__":
    raise SystemExit(main())
