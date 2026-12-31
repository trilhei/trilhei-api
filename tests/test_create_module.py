import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.create_module import create_module

ROOT = Path(__file__).parent.parent
FILES = {
    "__init__.py",
    "router.py",
    "schemas.py",
    "models.py",
    "service.py",
    "dependencies.py",
    "constants.py",
    "config.py",
    "utils.py",
    "exceptions.py",
}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Cópia do projeto, para o comando nunca mexer no de verdade."""
    ignore = shutil.ignore_patterns("__pycache__")
    for folder in ("src", "scripts", "tests"):
        shutil.copytree(ROOT / folder, tmp_path / folder, ignore=ignore)
    shutil.copy(ROOT / "pyproject.toml", tmp_path)
    return tmp_path


def snapshot(root: Path) -> dict[Path, bytes]:
    files = (file for file in root.rglob("*") if file.is_file())
    return {file: file.read_bytes() for file in files if "__pycache__" not in file.parts}


def run(project: Path, *command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", *command], cwd=project, capture_output=True, text=True, check=False
    )


def test_api_01_2_creates_a_module_that_passes_the_checks(project: Path) -> None:
    created = run(project, "scripts.create_module", "--module", "sample_plans")

    assert created.returncode == 0, created.stderr
    assert {file.name for file in (project / "src" / "sample_plans").glob("*.py")} == FILES
    assert "sample_plans" in (project / "src" / "api.py").read_text()
    for check in (
        ("ruff", "check", "."),
        ("ruff", "format", "--check", "."),
        ("mypy", "--cache-dir", str(ROOT / ".mypy_cache" / "module"), "src", "tests/sample_plans"),
        ("pytest", "-q", "tests/sample_plans", "tests/test_layers.py"),
    ):
        result = run(project, *check)
        assert result.returncode == 0, result.stdout + result.stderr


def test_two_modules_live_together(project: Path) -> None:
    for name in ("sample_one", "sample_two"):
        assert run(project, "scripts.create_module", "--module", name).returncode == 0

    assert run(project, "ruff", "check", ".").returncode == 0
    assert run(project, "pytest", "-q", "tests/sample_one", "tests/sample_two").returncode == 0


@pytest.mark.parametrize(
    "name",
    ["sample", "../x", "/x", "", "Tasks", "study-plans", "2tasks", "class", "main", "migrations"],
)
def test_api_01_3_refuses_and_changes_nothing(project: Path, name: str) -> None:
    create_module("sample", project)
    before = snapshot(project)

    result = run(project, "scripts.create_module", "--module", name)

    assert result.returncode != 0
    assert "Traceback" not in result.stderr
    assert snapshot(project) == before


def test_a_failure_in_the_middle_undoes_everything(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def full_disk(*_: str) -> str:
        raise OSError("disco cheio")

    before = snapshot(project)
    monkeypatch.setattr("scripts.create_module.register_router", full_disk)

    with pytest.raises(OSError, match="disco cheio"):
        create_module("sample", project)

    assert snapshot(project) == before
    assert not (project / "src" / "sample").exists()
