import sqlite3
import os
from config import DB_PATH


def get_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    with conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS oura_sleep (
                id              TEXT PRIMARY KEY,
                date            TEXT NOT NULL,
                score           INTEGER,
                total_sec       INTEGER,
                deep_sec        INTEGER,
                rem_sec         INTEGER,
                light_sec       INTEGER,
                awake_sec       INTEGER,
                efficiency      INTEGER,
                hr_avg          REAL,
                hrv_avg         REAL,
                breath_avg      REAL,
                bedtime_start   TEXT,
                bedtime_end     TEXT,
                sleep_phase_5_min TEXT,
                created_at      TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS apple_sleep (
                id              TEXT PRIMARY KEY,
                date            TEXT NOT NULL,
                total_sec       INTEGER,
                deep_sec        INTEGER,
                rem_sec         INTEGER,
                light_sec       INTEGER,
                awake_sec       INTEGER,
                hr_avg          REAL,
                hrv_avg         REAL,
                breath_avg      REAL,
                created_at      TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS room_sensors (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp   TEXT NOT NULL,
                co2         REAL,
                temperature REAL,
                humidity    REAL,
                light       REAL,
                sound       REAL,
                no2         REAL,
                voc         REAL,
                co          REAL
            );

            CREATE TABLE IF NOT EXISTS sync_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                source      TEXT NOT NULL,
                status      TEXT NOT NULL,
                message     TEXT,
                synced_at   TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS apple_sleep_stages (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                date        TEXT NOT NULL,
                start_time  TEXT NOT NULL,
                end_time    TEXT NOT NULL,
                stage       TEXT NOT NULL,
                duration_sec INTEGER NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_stages_date    ON apple_sleep_stages(date);
            CREATE INDEX IF NOT EXISTS idx_apple_date     ON apple_sleep(date);
            CREATE INDEX IF NOT EXISTS idx_room_timestamp ON room_sensors(timestamp);
        """)

    # ── Migrations for existing databases ────────────────────────────────────
    _migrate(conn)
    conn.close()


def _migrate(conn: sqlite3.Connection):
    """Apply schema migrations safely (idempotent)."""
    # Add Oura phase columns if missing
    existing = {r[1] for r in conn.execute("PRAGMA table_info(oura_sleep)")}
    for col, typ in [("bedtime_start", "TEXT"), ("bedtime_end", "TEXT"),
                     ("sleep_phase_5_min", "TEXT")]:
        if col not in existing:
            conn.execute(f"ALTER TABLE oura_sleep ADD COLUMN {col} {typ}")
    conn.commit()

    # Add breath_avg to apple_sleep if missing
    existing_apple = {r[1] for r in conn.execute("PRAGMA table_info(apple_sleep)")}
    if "breath_avg" not in existing_apple:
        conn.execute("ALTER TABLE apple_sleep ADD COLUMN breath_avg REAL")
    conn.commit()

    # Remove duplicate Apple sleep stages (keep lowest id per group)
    conn.execute("""
        DELETE FROM apple_sleep_stages
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM apple_sleep_stages
            GROUP BY date, start_time, stage
        )
    """)
    conn.commit()

    # Add UNIQUE index to prevent future duplicates
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_stages_unique
        ON apple_sleep_stages(date, start_time, stage)
    """)
    conn.commit()

    # Remove duplicate room_sensors (keep lowest id per timestamp)
    conn.execute("""
        DELETE FROM room_sensors
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM room_sensors
            GROUP BY timestamp
        )
    """)
    conn.commit()

    # Add UNIQUE index to prevent future duplicates in room_sensors
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_room_sensors_unique
        ON room_sensors(timestamp)
    """)
    conn.commit()

