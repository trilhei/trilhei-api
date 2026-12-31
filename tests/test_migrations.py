from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.exc import DBAPIError

from tests.database import ROOT, alembic_config, recreate_database


@pytest.fixture
def config() -> Config:
    return alembic_config(recreate_database("trilhei_test_migrations"))


def test_two_pull_requests_cannot_both_add_the_next_migration() -> None:
    heads = ScriptDirectory.from_config(alembic_config("unused")).get_heads()

    assert len(heads) == 1


def test_api_02_3_each_migration_runs_from_the_previous_one(config: Config) -> None:
    # A de exemplo entra junto, para a passagem de uma versão à outra valer desde a primeira
    config = alembic_config(config.attributes["url"], with_sample=True)
    revisions = [item.revision for item in ScriptDirectory.from_config(config).walk_revisions()]
    assert len(revisions) > 1

    for revision in reversed(revisions):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        command.upgrade(config, revision)


def test_a_migration_that_fails_leaves_nothing_behind(config: Config, tmp_path: Path) -> None:
    (tmp_path / "broken.py").write_text(
        "from alembic import op\n"
        "revision = 'broken'\n"
        "down_revision = '0001'\n"
        "def upgrade():\n"
        "    op.execute('CREATE TABLE half (id int)')\n"
        "    op.execute('SELECT 1 / 0')\n"
    )
    versions = config.get_main_option("version_locations") or str(ROOT / "migrations" / "versions")
    config.set_main_option("version_locations", f"{versions}:{tmp_path}")
    command.upgrade(config, "0001")

    with pytest.raises(DBAPIError, match="division by zero"):
        command.upgrade(config, "broken")

    # Se a tabela tivesse ficado, criá-la de novo falharia
    (tmp_path / "broken.py").write_text((tmp_path / "broken.py").read_text().replace("1 / 0", "1"))
    command.upgrade(config, "broken")


def test_api_02_3_models_match_the_migrations(config: Config) -> None:
    command.upgrade(config, "head")

    command.check(config)
