from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from pwdlib import PasswordHash
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL

PASSWORDS = PasswordHash.recommended()


def postgres_url(database):
    if isinstance(database, str) and database.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        return "postgresql+psycopg://" + database.split("://", 1)[1]
    return None


def engine_for(database):
    hosted = postgres_url(database)
    if hosted:
        from psycopg.types.string import TextLoader
        from sqlalchemy.pool import NullPool

        engine = create_engine(hosted, poolclass=NullPool, hide_parameters=True)

        @event.listens_for(engine, "connect")
        def configure_hosted(connection, _):
            # SQL ledger routes use ISO date strings for comparisons, formatting and JSON.
            connection.adapters.register_loader("date", TextLoader)

        @event.listens_for(engine, "before_cursor_execute", retval=True)
        def bind_raw_sql(_connection, _cursor, statement, parameters, context, _executemany):
            if context.compiled is None and "?" in statement:
                statement = statement.replace("%", "%%").replace("?", "%s")
            return statement, parameters
    else:
        engine = create_engine(URL.create("sqlite", database=str(database)))

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

    return engine


def begin_snapshot(connection):
    if connection.dialect.name == "postgresql":
        connection.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    else:
        connection.exec_driver_sql("BEGIN")


def serialize_write(connection):
    if connection.dialect.name == "postgresql":
        # Match the SQLite writer boundary while the application uses read/validate/write operations.
        connection.exec_driver_sql("SELECT pg_advisory_xact_lock(4680091286342274301)")
    else:
        connection.exec_driver_sql("BEGIN IMMEDIATE")


def migrate(path, revision="head"):
    if not postgres_url(path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    engine = engine_for(path)
    try:
        with engine.begin() as connection:
            if connection.dialect.name == "postgresql":
                serialize_write(connection)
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
