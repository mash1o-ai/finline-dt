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
        assert copy.execute("SELECT version_num FROM alembic_version").fetchone() == ("0003",)
        copy.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            copy.execute("INSERT INTO session VALUES ('digest', 'missing', 'csrf', 0)")



def test_m1_additive_upgrade_preserves_m0_account_and_session(tmp_path):
    path = tmp_path / "upgrade.sqlite"
    migrate(path, "0001")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as original:
        account = original.execute("SELECT * FROM account").fetchone()
        session = ("existing-digest", account[0], "existing-csrf", 1_900_000_000)
        original.execute("INSERT INTO session VALUES (?, ?, ?, ?)", session)
    migrate(path)
    with sqlite3.connect(path) as upgraded:
        assert upgraded.execute("SELECT * FROM account").fetchone() == account
        assert upgraded.execute("SELECT * FROM session").fetchone() == session
        assert upgraded.execute("SELECT version_num FROM alembic_version").fetchone() == ("0003",)
        assert upgraded.execute("PRAGMA foreign_key_check").fetchall() == []
        assert upgraded.execute("SELECT count(*) FROM family_membership").fetchone() == (0,)



def test_inventory_upgrade_preserves_existing_family_membership(tmp_path):
    path = tmp_path / "inventory-upgrade.sqlite"
    migrate(path, "0002")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as legacy:
        account = legacy.execute("SELECT id FROM account").fetchone()[0]
        legacy.execute("INSERT INTO family VALUES ('family', 'Existing family')")
        legacy.execute("INSERT INTO family_membership (family_id, account_id, role, joined_at) "
                       "VALUES ('family', ?, 'admin', 123)", (account,))
    migrate(path)
    with sqlite3.connect(path) as upgraded:
        assert upgraded.execute("SELECT version_num FROM alembic_version").fetchone() == ("0003",)
        assert upgraded.execute("SELECT account_id, role FROM family_membership").fetchone() == (account, "admin")
        assert upgraded.execute("SELECT count(*) FROM instrument").fetchone() == (0,)
        assert upgraded.execute("PRAGMA foreign_key_check").fetchall() == []
