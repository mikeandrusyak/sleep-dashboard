import requests
import logging
from datetime import datetime, timedelta
from db.models import get_connection
from config import THINGSPEAK_CHANNEL_ID, THINGSPEAK_READ_KEY

logger = logging.getLogger(__name__)
THINGSPEAK_API = "https://api.thingspeak.com/channels/{channel_id}/feeds.json"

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
            conn.execute("""
                INSERT OR IGNORE INTO room_sensors
                    (timestamp, co2, temperature, humidity, light, sound, no2, voc, co)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                feed.get("created_at"),
                row["co2"], row["temperature"], row["humidity"],
                row["light"], row["sound"],
                row["no2"], row["voc"], row["co"],
            ))
            inserted += 1
    conn.close()
    return inserted


def sync_thingspeak(minutes_back: int = 35):
    now = datetime.utcnow()
    start = (now - timedelta(minutes=minutes_back)).strftime("%Y-%m-%d %H:%M:%S")
    end = now.strftime("%Y-%m-%d %H:%M:%S")
    logger.info("Syncing ThingSpeak %s → %s", start, end)
    conn = get_connection()
    try:
        feeds = fetch_thingspeak(start, end)
        n = save_thingspeak(feeds)
        with conn:
            conn.execute(
                "INSERT INTO sync_log (source, status, message) VALUES (?, ?, ?)",
                ("thingspeak", "ok", f"Inserted {n} readings")
            )
        logger.info("ThingSpeak sync done: %d readings", n)
    except Exception as exc:
        with conn:
            conn.execute(
                "INSERT INTO sync_log (source, status, message) VALUES (?, ?, ?)",
                ("thingspeak", "error", str(exc))
            )
        logger.error("ThingSpeak sync failed: %s", exc)
    finally:
        conn.close()
