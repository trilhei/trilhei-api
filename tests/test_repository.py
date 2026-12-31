import subprocess
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).parent.parent


def test_api_01_6_only_the_example_configuration_is_tracked() -> None:
    result = subprocess.run(
        ["git", "ls-files", ".env*", "**/.env*"],  # noqa: S607 - o git do computador
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.split() == [".env.example"]


def test_api_01_6_example_only_points_to_this_computer() -> None:
    values = dotenv_values(ROOT / ".env.example")

    for name in ("DATABASE_URL", "MIGRATION_URL"):
        assert ":local-only@localhost:5432/" in (values[name] or "")


def test_each_file_has_at_most_250_lines() -> None:
    files = [file for folder in ("src", "scripts") for file in (ROOT / folder).rglob("*.py")]

    assert [file.name for file in files if len(file.read_text().splitlines()) > 250] == []
