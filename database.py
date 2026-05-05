import os
import sys
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def _data_dir() -> Path:
    """
    Writable runtime location for the database file.
    - Frozen (.exe): %APPDATA%/<APP_NAME>  — writable by standard users
    - Development:   project root
    """
    if getattr(sys, 'frozen', False):
        app_name = os.environ.get("APP_NAME", "StudentHelper")
        d = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / app_name
        d.mkdir(parents=True, exist_ok=True)
        return d
    return Path(__file__).resolve().parent


DB_PATH = _data_dir() / "studenthelper.db"
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def run_migrations():
    """Add columns introduced after the initial schema."""
    import sqlite3
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(chat_logs)")
        cols = {row[1] for row in cur.fetchall()}
        if "session_id" not in cols:
            cur.execute("ALTER TABLE chat_logs ADD COLUMN session_id TEXT")
            conn.commit()
    finally:
        conn.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
