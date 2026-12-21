"""Local SQLite connections for explicitly enabled meal history."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PATH = ROOT / ".data" / "meal_history.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meals (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    consumed_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    nutrition_json TEXT NOT NULL
);
"""


class HistoryUnavailable(RuntimeError):
    pass


def history_enabled() -> bool:
    load_dotenv(ROOT / ".env", override=False)
    return os.getenv("NUTRIVISION_HISTORY_ENABLED", "").strip().lower() == "true"


@contextmanager
def connect(path: Path):
    """Open an independent short-lived connection; commit/rollback and always close."""
    db = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete = ON")
        with db:
            db.execute(SCHEMA)
            db.execute(
                "CREATE INDEX IF NOT EXISTS meals_time_idx ON meals(consumed_at DESC, id DESC)"
            )
            yield db
    except (sqlite3.Error, OSError):
        raise HistoryUnavailable("Local meal history is unavailable.") from None
    finally:
        if db is not None:
            db.close()
