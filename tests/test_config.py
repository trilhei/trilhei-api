import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent


def start_server(folder: Path, variables: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Importa o servidor em um processo novo, longe do .env do computador."""
    environment = {"PATH": os.environ["PATH"], "PYTHONPATH": str(ROOT), **variables}
    return subprocess.run(
        [sys.executable, "-c", "import src.server"],
        cwd=folder,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_api_02_4_stops_with_the_missing_name(tmp_path: Path) -> None:
    result = start_server(tmp_path, {"ENVIRONMENT": "local"})

    assert result.returncode != 0
    assert "database_url\n  Field required" in result.stderr


@pytest.mark.parametrize(
    "url",
    [
        "secret-value",
        "postgresql://owner:secret-value@localhost/trilhei",  # driver errado
    ],
)
def test_api_02_4_hides_the_wrong_value(tmp_path: Path, url: str) -> None:
    result = start_server(tmp_path, {"ENVIRONMENT": "local", "DATABASE_URL": url})

    assert result.returncode != 0
    assert "database_url" in result.stderr
    assert "secret-value" not in result.stderr


def test_refuses_an_unknown_environment(tmp_path: Path) -> None:
    result = start_server(
        tmp_path,
        {"ENVIRONMENT": "prod", "DATABASE_URL": "postgresql+asyncpg://a:b@localhost/trilhei"},
    )

    assert result.returncode != 0
    assert "environment" in result.stderr
