"""Download the backup DB from Google Drive when local DB has no data."""
import logging
import os
import sqlite3

logger = logging.getLogger(__name__)

GDRIVE_FILE_ID = "16KuhIxVy2LVVwPxkujPsutom3W1qoJZJ"


def _has_data(db_path: str) -> bool:
    if not os.path.exists(db_path):
        return False
    try:
        conn = sqlite3.connect(db_path)
        for table in ("oura_sleep", "apple_sleep"):
            try:
                count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if count > 0:
                    conn.close()
                    return True
            except Exception:
                pass
        conn.close()
    except Exception:
        pass
    return False


def restore_if_empty(db_path: str) -> None:
    if _has_data(db_path):
        return
    logger.info("DB is empty or missing — downloading backup from Google Drive…")
    try:
        import gdown
        parent = os.path.dirname(db_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        gdown.download(id=GDRIVE_FILE_ID, output=db_path, quiet=False)
        logger.info("DB restored from Google Drive.")
    except ImportError:
        logger.warning("gdown not installed — skipping DB restore (pip install gdown)")
    except Exception as exc:
        logger.warning("Could not restore DB from Google Drive: %s", exc)
