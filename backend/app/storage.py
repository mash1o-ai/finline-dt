from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from pwdlib import PasswordHash
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL

PASSWORDS = PasswordHash.recommended()


def engine_for(path):
    engine = create_engine(URL.create("sqlite", database=str(path)))

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


def migrate(path, revision="head"):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    engine = engine_for(path)
    try:
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, revision)
    finally:
        engine.dispose()


def provision(path, username, password):
    engine = engine_for(path)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO account VALUES (?, ?, ?)",
                (uuid4().hex, username.strip().casefold(), PASSWORDS.hash(password)),
            )
    finally:
        engine.dispose()
