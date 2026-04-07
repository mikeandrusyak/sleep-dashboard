import logging
from apscheduler.schedulers.background import BackgroundScheduler
from collector.oura import sync_oura
from collector.thingspeak import sync_thingspeak

logger = logging.getLogger(__name__)


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="Europe/Zurich")

    # Oura: every morning at 08:00 (ring syncs overnight)
    scheduler.add_job(
        sync_oura,
        trigger="cron",
        hour=8,
        minute=0,
        id="oura_daily",
        kwargs={"days_back": 2},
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
