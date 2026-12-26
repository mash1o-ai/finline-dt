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
        assert copy.execute("SELECT version_num FROM alembic_version").fetchone() == ("0024",)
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
        assert upgraded.execute("SELECT version_num FROM alembic_version").fetchone() == ("0024",)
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
        assert upgraded.execute("SELECT version_num FROM alembic_version").fetchone() == ("0024",)
        assert upgraded.execute("SELECT account_id, role FROM family_membership").fetchone() == (account, "admin")
        assert upgraded.execute("SELECT count(*) FROM instrument").fetchone() == (0,)
        assert upgraded.execute("PRAGMA foreign_key_check").fetchall() == []



def test_calendar_upgrade_preserves_manual_cash_activity(tmp_path):
    path = tmp_path / "calendar-upgrade.sqlite"
    migrate(path, "0003")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as legacy:
        account = legacy.execute("SELECT id FROM account").fetchone()[0]
        legacy.execute("INSERT INTO instrument (id, owner_id, label, category, kind, notes) "
                       "VALUES ('loan', ?, 'Loan', 'liability', 'Home loan', '')", (account,))
        legacy.execute("INSERT INTO cash_event (id, instrument_id, label, kind, due_on, gross_paise, credit_paise) "
                       "VALUES ('bill', 'loan', 'Monthly EMI', 'debt_payment', '2026-12-25', 500000, 0)")
        legacy.execute("INSERT INTO cash_settlement (id, event_id, request_key, settled_on, amount_paise) "
                       "VALUES ('payment', 'bill', 'legacy-key', '2026-12-18', 300000)")
    migrate(path)
    with sqlite3.connect(path) as upgraded:
        assert upgraded.execute("SELECT version_num FROM alembic_version").fetchone() == ("0024",)
        assert upgraded.execute("SELECT id, commitment_id, certainty FROM cash_event").fetchone() == (
            "bill", None, "estimated",
        )
        assert upgraded.execute("SELECT amount_paise FROM cash_settlement").fetchone() == (300000,)
        assert upgraded.execute("PRAGMA foreign_key_check").fetchall() == []


def test_forecast_upgrade_preserves_calendar_and_accepts_new_payout_fields(tmp_path):
    path = tmp_path / "forecast-upgrade.sqlite"
    migrate(path, "0004")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as legacy:
        account = legacy.execute("SELECT id FROM account").fetchone()[0]
        legacy.execute("INSERT INTO instrument (id, owner_id, label, category, kind, notes) "
                       "VALUES ('income', ?, 'Income', 'income', 'Salary', '')", (account,))
        legacy.execute("INSERT INTO commitment (id, instrument_id, label, kind, frequency, starts_on, "
                       "gross_paise, credit_paise, certainty) VALUES "
                       "('series', 'income', 'Salary', 'earned_income', 'monthly', '2027-01-05', 500000, 0, 'confirmed')")
        legacy.execute("INSERT INTO cash_event (id, instrument_id, label, kind, due_on, gross_paise, credit_paise, "
                       "commitment_id, scheduled_on) VALUES "
                       "('salary', 'income', 'Salary', 'earned_income', '2027-01-05', 500000, 0, 'series', '2027-01-05')")
    migrate(path)
    with sqlite3.connect(path) as upgraded:
        assert upgraded.execute("SELECT commitment_id, scheduled_on, expected_interest_paise "
                                "FROM cash_event").fetchone() == ("series", "2027-01-05", None)
        assert upgraded.execute("SELECT version_num FROM alembic_version").fetchone() == ("0024",)
        assert upgraded.execute("PRAGMA foreign_key_check").fetchall() == []


def test_family_planning_upgrade_keeps_existing_membership_and_instruments(tmp_path):
    path = tmp_path / "planning-upgrade.sqlite"
    migrate(path, "0006")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as legacy:
        account = legacy.execute("SELECT id FROM account").fetchone()[0]
        legacy.execute("INSERT INTO family VALUES ('family', 'Existing family')")
        legacy.execute("INSERT INTO family_membership (family_id, account_id, role, joined_at) "
                       "VALUES ('family', ?, 'admin', 123)", (account,))
        legacy.execute("INSERT INTO instrument (id, owner_id, label, category, kind, notes) "
                       "VALUES ('item', ?, 'Personal account', 'account', 'Bank', '')", (account,))
    migrate(path)
    with sqlite3.connect(path) as upgraded:
        assert upgraded.execute("SELECT version_num FROM alembic_version").fetchone() == ("0024",)
        assert upgraded.execute("SELECT account_id FROM family_membership WHERE family_id = 'family'").fetchone() == (account,)
        assert upgraded.execute("SELECT owner_id FROM instrument WHERE id = 'item'").fetchone() == (account,)
        assert upgraded.execute("SELECT count(*) FROM family_plan_record").fetchone() == (0,)
        assert upgraded.execute("PRAGMA foreign_key_check").fetchall() == []


def test_existing_balance_grant_does_not_gain_history_after_upgrade(tmp_path):
    path = tmp_path / "family-dashboard-upgrade.sqlite"
    migrate(path, "0007")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as legacy:
        account = legacy.execute("SELECT id FROM account").fetchone()[0]
        legacy.execute("INSERT INTO family VALUES ('family', 'Existing family')")
        legacy.execute("INSERT INTO family_membership (family_id, account_id, role, joined_at) "
                       "VALUES ('family', ?, 'admin', 123)", (account,))
        legacy.execute("INSERT INTO instrument (id, owner_id, label, category, kind, notes) "
                       "VALUES ('item', ?, 'Personal account', 'account', 'Bank', '')", (account,))
        legacy.execute("INSERT INTO instrument_grant (family_id, instrument_id) VALUES ('family', 'item')")
    migrate(path)
    with sqlite3.connect(path) as upgraded:
        assert upgraded.execute("SELECT include_history, revoked_at FROM instrument_grant").fetchone() == (0, None)
        assert upgraded.execute("PRAGMA foreign_key_check").fetchall() == []


def test_model_upgrade_and_account_purge(tmp_path):
    path = tmp_path / "models.sqlite"
    migrate(path, "0011")
    provision(path, "fixture", "synthetic fixture passphrase")
    migrate(path)
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        actor, = db.execute("SELECT id FROM account").fetchone()
        db.execute("INSERT INTO model_profile (id,owner_id,model,status) VALUES ('profile', ?, 'brief', 'active')", (actor,))
        db.execute("INSERT INTO model_consent VALUES ('profile','allow_once','forecast',NULL,1)")
        db.execute("DELETE FROM account WHERE id=?", (actor,))
        for table in ("model_consent", "model_profile"):
            assert not db.execute(f"SELECT * FROM {table}").fetchall()


def test_index_upgrade_preserves_original_and_deletes_pages(tmp_path):
    path = tmp_path / "documents.sqlite"
    migrate(path, "0012")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO instrument (id,owner_id,label,category,kind,notes) "
                   "SELECT 'loan',id,'Test','liability','Home loan','' FROM account")
        db.execute("INSERT INTO instrument_document "
                   "(id,instrument_id,name,kind,digest,uploaded_at,content,fields,state) "
                   "VALUES ('doc','loan','test.txt','Statement','digest','2026-12-01',?,'[]','review')",
                   (b"EMI: 500",))
    migrate(path, "0019")
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO document_passage (document_id,page,sections) VALUES (?,?,?)",
                   ("doc", 1, '["EMI: 500"]'))
    migrate(path)
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        assert db.execute("SELECT content,index_revision FROM instrument_document").fetchone() == (b"EMI: 500", None)
        assert db.execute("SELECT vectors FROM document_passage").fetchone() == ('[{"emi": 1, "500": 1}]',)
        db.execute("DELETE FROM instrument_document")
        assert not db.execute("SELECT * FROM document_passage").fetchall()


def test_support_upgrade_and_privacy_on_account_deletion(tmp_path):
    path = tmp_path / "support.sqlite"
    migrate(path, "0016")
    for name in ("owner","operator"):
        provision(path,name,"synthetic fixture passphrase")
    migrate(path)
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        users = dict(db.execute("SELECT username,id FROM account"))
        db.execute("INSERT INTO support_ticket VALUES ('t',?,?,'Other','Help',NULL,'digest','Open','Normal',1,false,1)",
                   (users["owner"],users["operator"]))
        db.execute("INSERT INTO ticket_event (ticket,actor,internal,details) VALUES ('t',?,true,'{}')",
                   (users["operator"],))
        db.execute("DELETE FROM account WHERE username='operator'")
        assert db.execute("SELECT assigned FROM support_ticket").fetchone()==(None,)
        assert db.execute("SELECT actor FROM ticket_event").fetchone()==(None,)
        db.execute("DELETE FROM account WHERE username='owner'")
        assert not db.execute("SELECT * FROM support_ticket").fetchall()
        assert not db.execute("SELECT * FROM ticket_event").fetchall()


def test_asset_parts_preserve_old_links_and_cascade(tmp_path):
    path = tmp_path / "old.sqlite"
    migrate(path, "0017")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as db:
        owner = db.execute("SELECT id FROM account").fetchone()[0]
        for key, category, parent in [("house","asset",None),("policy","insurance","house"),
                                      ("cash","account",None),("loan","liability","cash")]:
            db.execute("INSERT INTO instrument (id,owner_id,label,category,kind,notes,related_id) "
                       "VALUES (?,?,?,?,?,'',?)", (key,owner,key,category,key,parent))
    migrate(path)
    with sqlite3.connect(path) as db:
        db.execute("PRAGMA foreign_keys=ON")
        assert db.execute("SELECT asset_id,part_id FROM asset_part").fetchall() == [("house","policy")]
        assert db.execute("SELECT related_id FROM instrument WHERE id='loan'").fetchone() == ("cash",)
        db.execute("DELETE FROM instrument WHERE id='policy'")
        assert db.execute("SELECT * FROM asset_part").fetchall() == []


def test_recovery_rows_expire_and_cascade_on_account_erasure(tmp_path):
    from app.finance_versions import prune_versions
    from app.storage import engine_for

    path = tmp_path / "versions.sqlite"
    migrate(path, "0018")
    provision(path, "owner", "synthetic version passphrase")
    migrate(path)
    with sqlite3.connect(path) as db:
        owner = db.execute("SELECT id FROM account").fetchone()[0]
        for key, expires in [("expired", 100), ("live", 101)]:
            db.execute("INSERT INTO finance_version VALUES (?,?,0,?,1,1,0)", (key, owner, expires))
            db.execute("INSERT INTO finance_version_row VALUES (?,0,'instrument_document','{}',?)", (key, b"test"))
    engine = engine_for(path)
    try:
        prune_versions(engine, 100)
        with engine.begin() as db:
            assert db.exec_driver_sql("SELECT version_id FROM finance_version_row").all() == [("live",)]
            db.exec_driver_sql("DELETE FROM account WHERE id=?", (owner,))
            assert db.exec_driver_sql("SELECT count(*) FROM finance_version").scalar() == 0
            assert db.exec_driver_sql("SELECT count(*) FROM finance_version_row").scalar() == 0
    finally:
        engine.dispose()


def test_ai_control_upgrade_keeps_saved_profile_local_until_opt_in(tmp_path):
    from app.disclosure import mode
    from app.storage import engine_for

    path = tmp_path / "m2.sqlite"
    migrate(path, "0020")
    provision(path, "fixture", "synthetic fixture passphrase")
    with sqlite3.connect(path) as db:
        owner, = db.execute("SELECT id FROM account").fetchone()
        db.execute("INSERT INTO hosted_model VALUES (?,?,?,?)", (owner, "claude", "fixture", b"opaque"))
    migrate(path)
    engine = engine_for(path)
    with engine.begin() as db:
        assert mode(db, owner) == "local"
        assert db.exec_driver_sql("SELECT credential FROM hosted_model").scalar() == b"opaque"
        db.exec_driver_sql("INSERT INTO ai_control(owner_id,mode,version) VALUES (?,?,?)",
                           (owner, "disabled", "v1"))
        db.exec_driver_sql("DELETE FROM account WHERE id=?", (owner,))
        assert db.exec_driver_sql("SELECT COUNT(*) FROM ai_control").scalar() == 0
    engine.dispose()
