import logging
from datetime import datetime, timedelta, date
from apscheduler.schedulers.background import BackgroundScheduler
from collector.oura import sync_oura
from collector.thingspeak import sync_thingspeak
from data_access.models import get_connection

logger = logging.getLogger(__name__)

MAX_BACKFILL_DAYS = 7


def _get_thingspeak_start() -> str:
    """Return the start timestamp for the next ThingSpeak sync.

    Always syncs from the last DB record so gaps caused by sleep/downtime
    are automatically backfilled on the next run.  Capped at MAX_BACKFILL_DAYS
    to avoid unbounded API calls on a fresh install.
    """
    conn = get_connection()
    try:
        row = conn.execute("SELECT max(timestamp) FROM room_sensors").fetchone()
    finally:
        conn.close()

    if row and row[0]:
        return row[0]
    return (datetime.utcnow() - timedelta(days=MAX_BACKFILL_DAYS)).strftime("%Y-%m-%d %H:%M:%S")


def sync_thingspeak_catchup():
    """ThingSpeak sync that always catches up from the last stored record."""
    sync_thingspeak(start_date=_get_thingspeak_start())


def run_boot_sync():
    """Checks the database for the last sync date and catches up to today."""
    logger.info("Starting boot-up synchronization...")
    conn = get_connection()

    # 1. Oura Sync
    try:
        row = conn.execute("SELECT max(date) FROM oura_sleep").fetchone()
        if row and row[0]:
            last_date = date.fromisoformat(row[0])
            start_sync = (last_date - timedelta(days=7)).isoformat()
        else:
            start_sync = (date.today() - timedelta(days=30)).isoformat()

        sync_oura(start_date=start_sync)
    except Exception as e:
        logger.error("Boot sync Oura failed: %s", e)

    conn.close()

    # 2. ThingSpeak Sync — reuse the same catchup logic as the interval job
    try:
        sync_thingspeak_catchup()
    except Exception as e:
        logger.error("Boot sync ThingSpeak failed: %s", e)

    logger.info("Boot-up synchronization finished.")


def start_scheduler() -> BackgroundScheduler:
    # Run a catch-up sync before starting the regular schedule
    run_boot_sync()

    scheduler = BackgroundScheduler(timezone="Europe/Zurich")

    # Oura: every morning at 08:00 (ring syncs overnight)
    scheduler.add_job(
        sync_oura,
        trigger="cron",
        hour=8,
        minute=0,
        id="oura_daily",
        kwargs={"days_back": 7},
    )

    # ThingSpeak: every 30 minutes, always from last DB record so gaps are backfilled
    scheduler.add_job(
        sync_thingspeak_catchup,
        trigger="interval",
        minutes=30,
        id="thingspeak_interval",
    )

    scheduler.start()
    logger.info("Scheduler started")
    return scheduler
