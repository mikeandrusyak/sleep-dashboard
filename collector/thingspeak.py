import requests
import logging
from datetime import datetime, timedelta
from data_access.models import get_connection
from config import THINGSPEAK_CHANNEL_ID, THINGSPEAK_READ_KEY

logger = logging.getLogger(__name__)
THINGSPEAK_API = "https://api.thingspeak.com/channels/{channel_id}/feeds.json"
CHUNK_DAYS = 1  # fetch one day at a time to stay under the 8000-record API limit

# Mapping ThingSpeak fields to sensor names.
# Adjust field1..field8 order to match your actual ThingSpeak channel setup.
FIELD_MAP = {
    "field1": "co2",
    "field2": "temperature",
    "field3": "humidity",
    "field4": "light",
    "field5": "sound",
    "field6": "no2",
    "field7": "voc",
    "field8": "co",
}


def _parse_ts(ts: str) -> datetime:
    """Parse ThingSpeak ISO timestamp or plain datetime string to UTC datetime."""
    ts = ts.strip().rstrip("Z").replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(ts, fmt)
        except ValueError:
            continue
    raise ValueError(f"Cannot parse timestamp: {ts!r}")


def fetch_thingspeak(start: str, end: str, results: int = 8000) -> list:
    url = THINGSPEAK_API.format(channel_id=THINGSPEAK_CHANNEL_ID)
    params = {
        "api_key": THINGSPEAK_READ_KEY,
        "start": start,
        "end": end,
        "results": results,
    }
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json().get("feeds", [])


def save_thingspeak(feeds: list):
    conn = get_connection()
    inserted = 0
    with conn:
        for feed in feeds:
            row = {col: None for col in FIELD_MAP.values()}
            for field, col in FIELD_MAP.items():
                val = feed.get(field)
                row[col] = float(val) if val is not None else None
            cur = conn.execute("""
                INSERT OR IGNORE INTO room_sensors
                    (timestamp, co2, temperature, humidity, light, sound, no2, voc, co)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                feed.get("created_at"),
                row["co2"], row["temperature"], row["humidity"],
                row["light"], row["sound"],
                row["no2"], row["voc"], row["co"],
            ))
            inserted += cur.rowcount
    conn.close()
    return inserted


def sync_thingspeak(minutes_back: int = 35, start_date: str = None, end_date: str = None):
    if not end_date:
        end_date = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    if not start_date:
        start_date = (datetime.utcnow() - timedelta(minutes=minutes_back)).strftime("%Y-%m-%d %H:%M:%S")

    start_dt = _parse_ts(start_date)
    end_dt = _parse_ts(end_date)

    # Split into daily chunks so we never hit the 8000-record limit
    chunks = []
    cur = start_dt
    while cur < end_dt:
        chunk_end = min(cur + timedelta(days=CHUNK_DAYS), end_dt)
        chunks.append((cur, chunk_end))
        cur = chunk_end

    logger.info("Syncing ThingSpeak %s → %s (%d chunk(s))", start_date, end_date, len(chunks))
    conn = get_connection()
    total = 0
    try:
        for chunk_start, chunk_end in chunks:
            feeds = fetch_thingspeak(
                chunk_start.strftime("%Y-%m-%d %H:%M:%S"),
                chunk_end.strftime("%Y-%m-%d %H:%M:%S"),
            )
            if feeds:
                total += save_thingspeak(feeds)

        with conn:
            conn.execute(
                "INSERT INTO sync_log (source, status, message) VALUES (?, ?, ?)",
                ("thingspeak", "ok",
                 f"Inserted {total} readings (range: {start_date} to {end_date}, {len(chunks)} chunk(s))"),
            )
        logger.info("ThingSpeak sync done: %d readings in %d chunk(s)", total, len(chunks))
    except Exception as exc:
        with conn:
            conn.execute(
                "INSERT INTO sync_log (source, status, message) VALUES (?, ?, ?)",
                ("thingspeak", "error", str(exc)),
            )
        logger.error("ThingSpeak sync failed: %s", exc)
    finally:
        conn.close()
