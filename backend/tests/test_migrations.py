import sqlite3

import pytest

from app.storage import migrate, provision


def test_migration_is_repeatable_and_backup_restores_ownership(tmp_path):
    path = tmp_path / "original.sqlite"
    restored = tmp_path / "restored.sqlite"
    migrate(path)
    provision(path, "fixture", "synthetic fixture passphrase")
    migrate(path)
    with sqlite3.connect(path) as original, sqlite3.connect(restored) as copy:
        expected = original.execute("SELECT id FROM account").fetchall()
        original.backup(copy)
    migrate(restored)
    with sqlite3.connect(restored) as copy:
        assert copy.execute("SELECT id FROM account").fetchall() == expected
        assert copy.execute("SELECT version_num FROM alembic_version").fetchone() == ("0001",)
        copy.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            copy.execute("INSERT INTO session VALUES ('digest', 'missing', 'csrf', 0)")
