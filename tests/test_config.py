import os
import subprocess
import sys
from pathlib import Path

import pytest
from dotenv import dotenv_values

from src.config import EXAMPLE_SECRET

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


ACCOUNTS = {
    "ENVIRONMENT": "local",
    "DATABASE_URL": "postgresql+asyncpg://a:b@localhost/trilhei",
    "ACCOUNTS_ENABLED": "true",
    "APP_URL": "http://localhost:5173",
    "APP_SECRET": EXAMPLE_SECRET,
}


def test_starts_with_accounts_on_and_off(tmp_path: Path) -> None:
    off = {name: ACCOUNTS[name] for name in ("ENVIRONMENT", "DATABASE_URL")}

    assert start_server(tmp_path, ACCOUNTS).returncode == 0
    assert start_server(tmp_path, off).returncode == 0


# O Compose envia o nome vazio quando o .env não o tem
@pytest.mark.parametrize("value", [None, ""])
@pytest.mark.parametrize("name", ["APP_URL", "APP_SECRET"])
def test_accounts_on_stops_with_the_missing_name(
    tmp_path: Path, name: str, value: str | None
) -> None:
    variables = {key: item for key, item in ACCOUNTS.items() if key != name}
    if value is not None:
        variables[name] = value

    result = start_server(tmp_path, variables)

    assert result.returncode != 0
    assert f"{name} is required" in result.stderr


@pytest.mark.parametrize("environment", ["preview", "production"])
def test_hosted_environments_refuse_the_example_secret(tmp_path: Path, environment: str) -> None:
    hosted = {**ACCOUNTS, "ENVIRONMENT": environment, "APP_URL": "https://app.test"}

    result = start_server(tmp_path, hosted)

    assert result.returncode != 0
    assert "APP_SECRET" in result.stderr
    assert EXAMPLE_SECRET not in result.stderr


def test_hosted_environments_need_https(tmp_path: Path) -> None:
    hosted = {
        **ACCOUNTS,
        "ENVIRONMENT": "preview",
        "APP_SECRET": "a-secret-of-another-place-1234567",
    }

    result = start_server(tmp_path, hosted)

    assert result.returncode != 0
    assert "APP_URL" in result.stderr


def test_hides_a_short_secret(tmp_path: Path) -> None:
    result = start_server(tmp_path, {**ACCOUNTS, "APP_SECRET": "secret-value"})

    assert result.returncode != 0
    assert "app_secret" in result.stderr
    assert "secret-value" not in result.stderr


@pytest.mark.parametrize(
    "url", ["app.test", "ftp://app.test", "https://app.test/path", "https://user:x@app.test"]
)
def test_app_url_is_only_an_origin(tmp_path: Path, url: str) -> None:
    result = start_server(tmp_path, {**ACCOUNTS, "APP_URL": url})

    assert result.returncode != 0
    assert "app_url" in result.stderr


def test_the_example_file_has_the_secret_that_hosting_refuses() -> None:
    assert dotenv_values(ROOT / ".env.example")["APP_SECRET"] == EXAMPLE_SECRET
