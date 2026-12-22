import os
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from pwdlib import PasswordHash
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL

PASSWORDS = PasswordHash.recommended()


def configured_database():
    host = os.environ.get("FINLIFE_PG_HOST")
    if host:
        return URL.create(
            "postgresql+psycopg", host=host, database=os.environ["POSTGRES_DB"],
            username=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
            port=int(os.environ.get("FINLIFE_PG_PORT", "5432")),
        )
    return Path(os.environ.get("FINLIFE_DB", "local/finlife.sqlite"))


def engine_for(path):
    if isinstance(path, URL):
        from psycopg import ClientCursor
        from psycopg.adapt import Loader

        class ISODateLoader(Loader):
            def load(self, data):
                return bytes(data).decode("ascii")

        engine = create_engine(
            path, pool_pre_ping=True,
            connect_args={"cursor_factory": ClientCursor, "options": "-c DateStyle=ISO,YMD"},
        )

        @event.listens_for(engine, "connect")
        def use_iso_dates(connection, _):
            connection.adapters.register_loader("date", ISODateLoader)

        @event.listens_for(engine, "before_cursor_execute", retval=True)
        def adapt_driver_sql(connection, cursor, statement, parameters, context, executemany):
            # The application uses positional DBAPI parameters with SQLite's qmark convention.
            if context.compiled is None and parameters and "?" in statement:
                statement = statement.replace("%", "%%").replace("?", "%s")
            return statement, parameters

        return engine

    engine = create_engine(URL.create("sqlite", database=str(path)))

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


def migrate(path, revision="head"):
    if not isinstance(path, URL):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    engine = engine_for(path)
    try:
        with engine.begin() as connection:
            if connection.dialect.name == "postgresql":
                begin_write(connection)
            config.attributes["connection"] = connection
            command.upgrade(config, revision)
    finally:
        engine.dispose()


def begin_write(connection):
    if connection.dialect.name == "postgresql":
        # Serialize the same read/modify/write operations guarded by BEGIN IMMEDIATE on SQLite.
        connection.exec_driver_sql("SELECT pg_advisory_xact_lock(41928001)")
    else:
        connection.exec_driver_sql("BEGIN IMMEDIATE")


def begin_snapshot(connection):
    if connection.dialect.name == "postgresql":
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    else:
        connection.exec_driver_sql("BEGIN")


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
