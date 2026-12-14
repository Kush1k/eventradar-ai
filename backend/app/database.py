import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import DeclarativeBase, sessionmaker


BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE_PATH = BACKEND_DIR / "data" / "eventradar.db"
load_dotenv(BACKEND_DIR / ".env", override=False)
DEFAULT_DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

database_url = os.getenv(
    "DATABASE_URL", f"sqlite:///{DEFAULT_DATABASE_PATH}"
)
engine = create_engine(
    database_url,
    connect_args={"check_same_thread": False} if database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def upgrade_sqlite_schema():
    """Additive migrations for databases created by earlier EventRadar builds."""
    if not database_url.startswith("sqlite"):
        return
    additions = {
        "events": {
            "sources": "JSON NOT NULL DEFAULT '[]'",
            "eligibility_label": "VARCHAR(30) NOT NULL DEFAULT 'UNCLEAR'",
            "eligibility_reason": "VARCHAR(700) NOT NULL DEFAULT 'Eligibility not specified; confirm with organiser.'",
            "registration_url": "VARCHAR(1000)",
            "registration_status": "VARCHAR(30) NOT NULL DEFAULT 'UNVERIFIED'",
            "verification_status": "VARCHAR(30) NOT NULL DEFAULT 'UNVERIFIED'",
            "verification_reason": "VARCHAR(700) NOT NULL DEFAULT 'Registration status has not been verified yet.'",
            "team_size": "VARCHAR(30)",
            "registration_fee": "VARCHAR(100)",
            "prize_pool": "VARCHAR(150)",
            "retrieved_at": "DATETIME",
        },
        "student_profiles": {
            "team_size": "VARCHAR(30)",
            "participation_mode": "VARCHAR(30) NOT NULL DEFAULT 'Any'",
            "search_window_days": "INTEGER NOT NULL DEFAULT 60",
        },
    }
    inspector = inspect(engine)
    with engine.begin() as connection:
        for table, columns in additions.items():
            if not inspector.has_table(table):
                continue
            existing = {column["name"] for column in inspector.get_columns(table)}
            for name, definition in columns.items():
                if name not in existing:
                    connection.exec_driver_sql(
                        f'ALTER TABLE "{table}" ADD COLUMN "{name}" {definition}'
                    )
        if inspector.has_table("events"):
            connection.exec_driver_sql(
                "UPDATE events SET retrieved_at = discovered_at WHERE retrieved_at IS NULL"
            )
