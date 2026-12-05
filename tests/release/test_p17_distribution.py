"""Tests for Phase 17 (P17.01-P17.04) launcher doctor, provider config examples, ops docs, and release packaging."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest
import yaml

from api import launcher, release
from engines.connections import EngineConnectionRef, EnvCredentialResolver

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_p17_01_launcher_doctor_checks_required_optional_dotenv_and_cli(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify doctor distinguishes required PASS/FAIL from optional WARN and safely loads .env."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# Comment line\n"
        "AI_VILLAGE_API_PORT=9100\n"
        "QUOTED_VAL=\"hello_world\"\n"
        "EXISTING_VAR=from_file\n"
        "EMPTY_KEY=\n"
        "EMPTY_QUOTED=\"\"\n",
        encoding="utf-8",
    )
    fake_env: dict[str, str] = {"EXISTING_VAR": "preserve_existing"}
    loaded = launcher.load_dotenv_safe(env_file, environ=fake_env)
    assert set(loaded) == {"AI_VILLAGE_API_PORT", "QUOTED_VAL"}
    assert fake_env["EXISTING_VAR"] == "preserve_existing"
    assert fake_env["QUOTED_VAL"] == "hello_world"
    assert "EMPTY_KEY" not in fake_env
    assert "EMPTY_QUOTED" not in fake_env

    # Happy path with stubbed checkers
    report_ok = launcher.run_doctor(
        repo_root=REPO_ROOT,
        host="127.0.0.1",
        port=8765,
        db_path=tmp_path / "runtime" / "village.db",
        check_port=True,
        port_conflict_is_fatal=True,
        check_cli=False,
        import_checker=lambda _mod: True,
        port_checker=lambda _h, _p: True,
    )
    assert report_ok.ok is True
    assert report_ok.summary["fail"] == 0

    # Missing optional package yields WARN but stays ok=True
    report_warn = launcher.run_doctor(
        repo_root=REPO_ROOT,
        host="127.0.0.1",
        port=8765,
        db_path=tmp_path / "runtime2" / "village.db",
        check_port=True,
        port_conflict_is_fatal=True,
        check_cli=False,
        import_checker=lambda mod: mod != "playwright",
        port_checker=lambda _h, _p: True,
    )
    assert report_warn.ok is True
    opt_check = next(c for c in report_warn.checks if c.name == "optional_tool_packages")
    assert opt_check.status == "WARN"
    assert "playwright" in opt_check.detail

    # Missing required package yields FAIL & ok=False
    report_fail = launcher.run_doctor(
        repo_root=REPO_ROOT,
        host="127.0.0.1",
        port=8765,
        db_path=tmp_path / "runtime3" / "village.db",
        check_port=True,
        port_conflict_is_fatal=True,
        check_cli=False,
        import_checker=lambda mod: mod != "fastapi",
        port_checker=lambda _h, _p: True,
    )
    assert report_fail.ok is False
    req_check = next(c for c in report_fail.checks if c.name == "required_python_packages")
    assert req_check.status == "FAIL"
    assert req_check.remediation

    # Busy port is FAIL when launching, WARN when check_only
    report_busy_launch = launcher.run_doctor(
        repo_root=REPO_ROOT,
        host="127.0.0.1",
        port=8000,
        db_path=tmp_path / "runtime4" / "village.db",
        check_port=True,
        port_conflict_is_fatal=True,
        check_cli=False,
        import_checker=lambda _mod: True,
        port_checker=lambda _h, _p: False,
    )
    assert report_busy_launch.ok is False
    assert next(c for c in report_busy_launch.checks if c.name == "api_port").status == "FAIL"

    report_busy_check = launcher.run_doctor(
        repo_root=REPO_ROOT,
        host="127.0.0.1",
        port=8000,
        db_path=tmp_path / "runtime5" / "village.db",
        check_port=True,
        port_conflict_is_fatal=False,
        check_cli=False,
        import_checker=lambda _mod: True,
        port_checker=lambda _h, _p: False,
    )
    assert report_busy_check.ok is True
    assert next(c for c in report_busy_check.checks if c.name == "api_port").status == "WARN"

    # CLI --check-only --json end-to-end invocation (using fresh temp runtime dir)
    monkeypatch.setenv("AI_VILLAGE_RUNTIME_DIR", str(tmp_path / "cli_rt"))
    monkeypatch.setenv("AI_VILLAGE_DB_PATH", str(tmp_path / "cli_rt" / "test.db"))
    capsys_out = subprocess.run(
        [sys.executable, "-m", "api.launcher", "--check-only", "--json", "--skip-cli-probe", "--port", "59991"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert capsys_out.returncode == 0, capsys_out.stderr
    parsed = json.loads(capsys_out.stdout)
    assert parsed["ok"] is True


def test_p17_02_provider_config_examples_valid_and_secret_free() -> None:
    """Validate all P17.02 provider config YAML files against EngineConnectionRef and EnvCredentialResolver."""
    examples_dir = REPO_ROOT / "docs" / "config" / "examples"
    expected_files = [
        "connections.antigravity-default.yaml",
        "connections.gemini-multi-key.yaml",
        "connections.multi-provider-optional.yaml",
        "README.md",
    ]
    for name in expected_files:
        assert (examples_dir / name).is_file(), f"Missing P17.02 file: {name}"

    resolver = EnvCredentialResolver(
        environ={
            "GEMINI_API_KEY_PRIMARY": "demo-primary-val-123456",
            "GEMINI_API_KEY_SECONDARY": "demo-secondary-val-654321",
            "OPENAI_API_KEY": "demo-openai-val-987654",
        }
    )

    validated_counts: dict[str, int] = {}
    for yaml_name in expected_files[:3]:
        raw_text = (examples_dir / yaml_name).read_text(encoding="utf-8")
        data = yaml.safe_load(raw_text)
        assert isinstance(data, dict)
        assert data.get("schema_version") == "1.0.0"
        conns = data.get("connections")
        assert isinstance(conns, list) and len(conns) >= 1
        validated_counts[yaml_name] = len(conns)
        for item in conns:
            ref = EngineConnectionRef.model_validate(item)
            if ref.credential_ref is not None:
                assert ref.credential_ref.startswith("env:")
                assert resolver.is_configured(ref.credential_ref) is True

    assert validated_counts["connections.gemini-multi-key.yaml"] == 2
    assert validated_counts["connections.multi-provider-optional.yaml"] == 5


def test_p17_03_operations_guide_and_readme_cover_required_topics() -> None:
    """Verify P17.03 user guide and README cover launcher, usage, approvals, vault, BYOK, backup, and SSE recovery."""
    guide_path = REPO_ROOT / "docs" / "operations" / "MISSION_CONTROL_USER_GUIDE.md"
    assert guide_path.is_file()
    guide_text = guide_path.read_text(encoding="utf-8")

    # Balanced code fences check
    fence_count = sum(1 for line in guide_text.splitlines() if line.strip().startswith("```"))
    assert fence_count % 2 == 0

    for required_term in (
        "api.launcher",
        "UNAVAILABLE_FROM_PROVIDER",
        "Action Inbox",
        "SHA-256",
        "credential_ref",
        "PRAGMA integrity_check",
        "start_from_latest",
        "Đánh dấu đã xử lý",
    ):
        assert required_term in guide_text, f"Missing required ops topic in guide: {required_term}"

    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "api.launcher" in readme_text
    assert "MISSION_CONTROL_USER_GUIDE.md" in readme_text


def _init_mini_git_repo(repo_dir: Path) -> None:
    """Create a deterministic temporary Git repository for isolated release packager testing."""
    subprocess.run(["git", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(repo_dir), check=True, capture_output=True)


def test_p17_04_deterministic_release_packager_verification_tamper_and_secret_fail_closed(
    tmp_path: Path,
) -> None:
    """Verify release build excludes secrets/.runtime, is deterministic, detects tampering, and blocks raw secrets."""
    repo = tmp_path / "mini_repo"
    repo.mkdir()
    _init_mini_git_repo(repo)

    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("VALUE = 42\n", encoding="utf-8")
    (repo / ".env.example").write_text("OPENAI_API_KEY=\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".env\n.runtime/\n", encoding="utf-8")
    # Sensitive/runtime files that must never be packaged even if untracked or ignored
    (repo / ".env").write_text("OPENAI_API_KEY=should_never_ship\n", encoding="utf-8")
    (repo / ".runtime").mkdir()
    (repo / ".runtime" / "ai_village.db").write_bytes(b"SQLite format 3\x00dummy")

    subprocess.run(["git", "add", "src/app.py", ".env.example", ".gitignore"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo), check=True, capture_output=True)

    out1 = tmp_path / "rel1"
    out2 = tmp_path / "rel2"
    res1 = release.build_release_package(repo_root=repo, output_dir=out1, version="0.17.0", verify_after=True)
    res2 = release.build_release_package(repo_root=repo, output_dir=out2, version="0.17.0", verify_after=True)

    assert res1.verified is True and res1.verify_errors == []
    assert res1.manifest.dirty is False
    assert res1.manifest.source_tree_sha256 == res2.manifest.source_tree_sha256
    assert res1.manifest.archive_sha256 == res2.manifest.archive_sha256
    assert {f.path for f in res1.manifest.files} == {".env.example", ".gitignore", "src/app.py"}

    with zipfile.ZipFile(res1.archive_path, "r") as zf:
        names = set(zf.namelist())
        assert ".env" not in names
        assert ".runtime/ai_village.db" not in names

    # Corrupt archive byte and confirm fail-closed verification
    tamper_zip = Path(res1.archive_path)
    raw = bytearray(tamper_zip.read_bytes())
    raw[-1] ^= 0xFF
    tamper_zip.write_bytes(bytes(raw))
    ok_after_tamper, errs = release.verify_release_package(tamper_zip, Path(res1.manifest_path))
    assert ok_after_tamper is False
    assert errs

    # Fail closed if a non-test tracked file embeds a raw key
    fake_secret = "sk-" + "a1b2c3d4e5f6g7h8i9j0k1l2"
    (repo / "src" / "leak.py").write_text(f'TOKEN = "{fake_secret}"\n', encoding="utf-8")
    subprocess.run(["git", "add", "src/leak.py"], cwd=str(repo), check=True, capture_output=True)
    with pytest.raises(release.ReleaseSecurityError, match="OPENAI_OR_PREFIXED_KEY"):
        release.build_release_package(repo_root=repo, output_dir=tmp_path / "rel3", version="0.17.0")


def test_p17_release_version_metadata_aligned() -> None:
    """Verify pyproject.toml, ui/package.json, release CLI default, and API app share 0.17.0."""
    import tomllib
    from api.app import create_api_app

    pyproject_data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    ui_pkg = json.loads((REPO_ROOT / "ui" / "package.json").read_text(encoding="utf-8"))
    expected = release.build_parser().get_default("version")
    assert expected == "0.17.0"
    assert pyproject_data["project"]["version"] == expected
    assert ui_pkg["version"] == expected
    assert create_api_app(owns_container=False).version == expected
