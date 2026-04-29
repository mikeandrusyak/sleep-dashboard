import logging
from datetime import datetime, timedelta, date
from apscheduler.schedulers.background import BackgroundScheduler
from collector.oura import sync_oura
from collector.thingspeak import sync_thingspeak
from db.models import get_connection

logger = logging.getLogger(__name__)


def run_boot_sync():
    """Checks the database for the last sync date and catches up to today."""
    logger.info("Starting boot-up synchronization...")
    conn = get_connection()
    
    # 1. Oura Sync
    try:
        row = conn.execute("SELECT max(date) FROM oura_sleep").fetchone()
        # If DB is empty, look back 30 days; otherwise go 7 days before max to
        # backfill any days the API returned late (Oura can delay data by 1-2 days)
        if row and row[0]:
            last_date = date.fromisoformat(row[0])
            start_sync = (last_date - timedelta(days=7)).isoformat()
        else:
            start_sync = (date.today() - timedelta(days=30)).isoformat()

        sync_oura(start_date=start_sync)
    except Exception as e:
        logger.error("Boot sync Oura failed: %s", e)

    # 2. ThingSpeak Sync
    try:
        row = conn.execute("SELECT max(timestamp) FROM room_sensors").fetchone()
        if row and row[0]:
            # Use the last timestamp directly (it will skip duplicates via INSERT OR IGNORE)
            last_ts = row[0]
            sync_thingspeak(start_date=last_ts)
        else:
            # If no data, sync last 7 days (10080 minutes)
            sync_thingspeak(minutes_back=10080)
    except Exception as e:
        logger.error("Boot sync ThingSpeak failed: %s", e)
    
    conn.close()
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

    # ThingSpeak: every 30 minutes
    scheduler.add_job(
        sync_thingspeak,
        trigger="interval",
        minutes=30,
        id="thingspeak_interval",
        kwargs={"minutes_back": 35},
    )

    scheduler.start()
    logger.info("Scheduler started")
    return scheduler
