from apscheduler.schedulers.background import BackgroundScheduler
import logging

logger = logging.getLogger(__name__)

def start():
    from .email_fetcher import fetch_emails

    scheduler = BackgroundScheduler()
    # Add job to fetch emails every 5 minutes
    scheduler.add_job(
        fetch_emails,
        'interval',
        minutes=5,
        id='fetch_emails_job',
        replace_existing=True
    )
    scheduler.start()
    logger.info("Background Email Fetcher Scheduler started (runs every 5 minutes).")
