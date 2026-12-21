import re
from pathlib import Path

import pytest

from app.extensions import db
import app.models

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TABLES = {
    "source_record", "golden_profile", "identity_link", "consent",
    "segment", "merge_audit", "review_queue",
}


def migration_files():
    return sorted((ROOT / "migrations" / "versions").glob("*.py"))


def migration_text():
    return "\n".join(path.read_text(encoding="utf-8") for path in migration_files())


def test_models_define_exactly_the_seven_project_tables():
    assert set(db.metadata.tables) == EXPECTED_TABLES


def test_migration_workspace_and_a_version_file_exist():
    assert (ROOT / "migrations" / "env.py").exists()
    assert (ROOT / "migrations" / "alembic.ini").exists()
    assert len(migration_files()) >= 1


@pytest.mark.parametrize("table", sorted(EXPECTED_TABLES))
def test_every_table_is_created_by_a_migration(table):
    # an EMPTY migration (the classic trap) would fail here
    pattern = rf"create_table\(\s*['\"]{table}['\"]"
    assert re.search(pattern, migration_text()), f"no migration creates {table}"


def test_the_migration_can_be_undone():
    text = migration_text()
    assert "def downgrade" in text
    for table in EXPECTED_TABLES:
        assert re.search(rf"drop_table\(\s*['\"]{table}['\"]", text), f"downgrade does not drop {table}"


# the migration really creates (and undoes) every table the models define
# (The real proof is "flask db upgrade" on an empty database, done in Workbench)