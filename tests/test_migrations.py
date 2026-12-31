import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from tests.database import alembic_config, recreate_database


@pytest.fixture
def config() -> Config:
    return alembic_config(recreate_database("trilhei_test_migrations"))


def test_two_pull_requests_cannot_both_add_the_next_migration() -> None:
    heads = ScriptDirectory.from_config(alembic_config("unused")).get_heads()

    assert len(heads) == 1


def test_api_02_3_each_migration_runs_from_the_previous_one(config: Config) -> None:
    revisions = [item.revision for item in ScriptDirectory.from_config(config).walk_revisions()]

    for revision in reversed(revisions):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        command.upgrade(config, revision)


def test_api_02_3_models_match_the_migrations(config: Config) -> None:
    command.upgrade(config, "head")

    command.check(config)
