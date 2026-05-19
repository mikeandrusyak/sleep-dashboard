import requests
import logging
from datetime import date, timedelta
from data_access.models import get_connection
from config import OURA_TOKEN

logger = logging.getLogger(__name__)
OURA_SLEEP_API = "https://api.ouraring.com/v2/usercollection/sleep"
OURA_DAILY_API = "https://api.ouraring.com/v2/usercollection/daily_sleep"


def _headers():
    return {"Authorization": f"Bearer {OURA_TOKEN}"}


def fetch_oura_sleep(start_date: str, end_date: str) -> list:
    params = {"start_date": start_date, "end_date": end_date}
    resp = requests.get(OURA_SLEEP_API, headers=_headers(), params=params, timeout=30)
    resp.raise_for_status()
    return resp.json().get("data", [])


def fetch_oura_scores(start_date: str, end_date: str) -> dict:
    """Returns {date: score} from daily_sleep endpoint."""
    params = {"start_date": start_date, "end_date": end_date}
    resp = requests.get(OURA_DAILY_API, headers=_headers(), params=params, timeout=30)
    resp.raise_for_status()
    return {r["day"]: r.get("score") for r in resp.json().get("data", [])}


def parse_seconds(val) -> int | None:
    return int(val) if val is not None else None


def save_oura_sleep(records: list, scores: dict):
    conn = get_connection()
    inserted = 0
    with conn:
        for r in records:
            if r.get("type") != "long_sleep":
                continue
            conn.execute("""
                INSERT OR REPLACE INTO oura_sleep
                    (id, date, score, total_sec, deep_sec, rem_sec,
                     light_sec, awake_sec, efficiency, hr_avg, hrv_avg, breath_avg,
                     bedtime_start, bedtime_end, sleep_phase_5_min)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                r["id"],
                r["day"],
                scores.get(r["day"]),
                parse_seconds(r.get("total_sleep_duration")),
                parse_seconds(r.get("deep_sleep_duration")),
                parse_seconds(r.get("rem_sleep_duration")),
                parse_seconds(r.get("light_sleep_duration")),
                parse_seconds(r.get("awake_time")),
                r.get("efficiency"),
                r.get("average_heart_rate"),
                r.get("average_hrv"),
                r.get("average_breath"),
                r.get("bedtime_start"),
                r.get("bedtime_end"),
                r.get("sleep_phase_5_min"),
            ))
            inserted += 1
    conn.close()
    return inserted


def sync_oura(days_back: int = 1, start_date: str = None, end_date: str = None):
    if not end_date:
        end_date = date.today().isoformat()
    if not start_date:
        start_date = (date.today() - timedelta(days=days_back)).isoformat()
    
    logger.info("Syncing Oura sleep %s → %s", start_date, end_date)
    conn = get_connection()
    try:
        records = fetch_oura_sleep(start_date, end_date)
        scores = fetch_oura_scores(start_date, end_date)
        n = save_oura_sleep(records, scores)
        with conn:
            conn.execute(
                "INSERT INTO sync_log (source, status, message) VALUES (?, ?, ?)",
                ("oura", "ok", f"Inserted/updated {n} records (range: {start_date} to {end_date})")
            )
        logger.info("Oura sync done: %d records", n)
    except Exception as exc:
        with conn:
            conn.execute(
                "INSERT INTO sync_log (source, status, message) VALUES (?, ?, ?)",
                ("oura", "error", str(exc))
            )
        logger.error("Oura sync failed: %s", exc)
    finally:
        conn.close()
