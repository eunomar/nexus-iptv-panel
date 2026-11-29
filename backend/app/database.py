from __future__ import annotations

import logging
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import settings

logger = logging.getLogger(__name__)


class Base(DeclarativeBase):
    pass


def _engine_kwargs() -> dict:
    kwargs: dict = {"pool_pre_ping": True, "future": True}
    if settings.database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if settings.database_url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
        else:
            db_path = settings.database_url.removeprefix("sqlite:///")
            if not db_path.startswith(":memory:"):
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    return kwargs


engine = create_engine(settings.database_url, **_engine_kwargs())


if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _apply_lightweight_migrations() -> None:
    """Add columns introduced after the first deploy without requiring Alembic."""
    inspector = inspect(engine)
    if "media_sources" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("media_sources")}
    statements: list[str] = []
    if settings.is_sqlite:
        boolean_type, timestamp_type, boolean_default = "BOOLEAN", "DATETIME", "0"
    else:
        boolean_type, timestamp_type, boolean_default = "BOOLEAN", "TIMESTAMP WITH TIME ZONE", "FALSE"
    if "auto_sync_enabled" not in columns:
        statements.append(
            f"ALTER TABLE media_sources ADD COLUMN auto_sync_enabled "
            f"{boolean_type} NOT NULL DEFAULT {boolean_default}"
        )
    if "sync_interval_minutes" not in columns:
        statements.append(
            "ALTER TABLE media_sources ADD COLUMN sync_interval_minutes INTEGER NOT NULL DEFAULT 360"
        )
    if "next_sync_at" not in columns:
        statements.append(
            f"ALTER TABLE media_sources ADD COLUMN next_sync_at {timestamp_type} NULL"
        )
    if statements:
        with engine.begin() as connection:
            for statement in statements:
                connection.execute(text(statement))
        logger.info("Applied media scheduler migrations: %s", ", ".join(statements))
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_media_sources_next_sync_at "
                "ON media_sources (next_sync_at)"
            )
        )

    tables = inspector.get_table_names()
    login_credits_added = False
    if "admin_users" in tables:
        admin_columns = {column["name"] for column in inspector.get_columns("admin_users")}
        admin_statements: list[str] = []
        if "role" not in admin_columns:
            admin_statements.append(
                "ALTER TABLE admin_users ADD COLUMN role VARCHAR(20) NOT NULL DEFAULT 'admin'"
            )
        if "full_name" not in admin_columns:
            admin_statements.append("ALTER TABLE admin_users ADD COLUMN full_name VARCHAR(160) NULL")
        if "max_clients" not in admin_columns:
            admin_statements.append(
                "ALTER TABLE admin_users ADD COLUMN max_clients INTEGER NOT NULL DEFAULT 0"
            )
        if "login_credits" not in admin_columns:
            admin_statements.append(
                "ALTER TABLE admin_users ADD COLUMN login_credits INTEGER NOT NULL DEFAULT 0"
            )
            login_credits_added = True
        if admin_statements:
            with engine.begin() as connection:
                for statement in admin_statements:
                    connection.execute(text(statement))
            logger.info("Applied reseller account migrations: %s", ", ".join(admin_statements))
        with engine.begin() as connection:
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_admin_users_role ON admin_users (role)")
            )

    if "clients" in tables:
        client_columns = {column["name"] for column in inspector.get_columns("clients")}
        if "is_trial" not in client_columns:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        f"ALTER TABLE clients ADD COLUMN is_trial "
                        f"{boolean_type} NOT NULL DEFAULT {boolean_default}"
                    )
                )
            logger.info("Applied trial client migration: clients.is_trial")
        if "reseller_id" not in client_columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE clients ADD COLUMN reseller_id INTEGER NULL")
                )
            logger.info("Applied reseller client migration: clients.reseller_id")
        with engine.begin() as connection:
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_clients_is_trial ON clients (is_trial)")
            )
            connection.execute(
                text("CREATE INDEX IF NOT EXISTS ix_clients_reseller_id ON clients (reseller_id)")
            )

    for table_name in ("movies", "series"):
        if table_name not in tables:
            continue
        media_columns = {column["name"] for column in inspector.get_columns(table_name)}
        if "is_manual" not in media_columns:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        f"ALTER TABLE {table_name} ADD COLUMN is_manual "
                        f"{boolean_type} NOT NULL DEFAULT {boolean_default}"
                    )
                )
                connection.execute(
                    text(
                        f"UPDATE {table_name} SET is_manual = "
                        f"{'1' if settings.is_sqlite else 'TRUE'} "
                        "WHERE source_id IN ("
                        "SELECT id FROM media_sources WHERE source_type = 'manual'"
                        ")"
                    )
                )
            logger.info("Applied manual media migration: %s.is_manual", table_name)

    if login_credits_added and "clients" in tables:
        # Convert the old "max clients" quota into the remaining credit balance.
        with engine.begin() as connection:
            connection.execute(
                text(
                    """
                    UPDATE admin_users
                    SET login_credits = CASE
                        WHEN COALESCE(max_clients, 0) - COALESCE((
                            SELECT COUNT(*) FROM clients
                            WHERE clients.reseller_id = admin_users.id
                              AND clients.is_trial = 0
                        ), 0) > 0
                        THEN COALESCE(max_clients, 0) - COALESCE((
                            SELECT COUNT(*) FROM clients
                            WHERE clients.reseller_id = admin_users.id
                              AND clients.is_trial = 0
                        ), 0)
                        ELSE 0
                    END
                    WHERE role = 'reseller'
                    """
                )
            )
        logger.info("Migrated reseller quotas to login credits")


def create_tables() -> None:
    # Importing models registers all tables on Base.metadata.
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _apply_lightweight_migrations()
    logger.info("Database schema ready (%s)", settings.database_url.split("@")[-1])
