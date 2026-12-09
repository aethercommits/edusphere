import logging
from typing import List

from app.core.config import get_settings
from app.core.email_service import send_email_sync
from app.tasks.celery_app import celery_app

logger = logging.getLogger("educorner.tasks")
settings = get_settings()


@celery_app.task(name="educorner.send_email_notification")
def send_email_notification_task(to_addresses: List[str], subject: str, html_body: str) -> bool:
    return send_email_sync(to_addresses=to_addresses, subject=subject, html_body=html_body)


def dispatch_email_async(to_addresses: List[str], subject: str, html_body: str) -> None:
    """Queue email on Celery worker when Redis broker is online; otherwise execute synchronously."""
    try:
        import redis
        r = redis.Redis.from_url(settings.CELERY_BROKER_URL, socket_connect_timeout=0.3)
        r.ping()
        send_email_notification_task.delay(to_addresses, subject, html_body)
        return
    except Exception:
        pass
    send_email_sync(to_addresses=to_addresses, subject=subject, html_body=html_body)
