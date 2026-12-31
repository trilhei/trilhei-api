import re
from pathlib import Path

WORKFLOWS = Path(__file__).parent.parent / ".github" / "workflows"


def read_workflows() -> str:
    return "\n".join(file.read_text() for file in WORKFLOWS.glob("*.yml"))


def test_actions_are_pinned_by_commit() -> None:
    used = re.findall(r"uses: (\S+)", read_workflows())

    assert used
    assert [action for action in used if not re.search(r"@[0-9a-f]{40}$", action)] == []


def test_token_can_only_read_the_repository() -> None:
    workflows = read_workflows()

    assert re.findall(r"^permissions:\n  contents: read$", workflows, re.MULTILINE)
    assert not re.search(r": write\b", workflows)


def test_versions_come_from_the_lock_file() -> None:
    """Com `--frozen`, uma biblioteca fora do `uv.lock` passaria sem ninguém ver."""
    commands = re.findall(r"uv sync.*", read_workflows())

    assert set(commands) == {"uv sync --locked"}
