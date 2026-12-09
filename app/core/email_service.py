import logging
import smtplib
from email.message import EmailMessage
from typing import List, Optional

from app.core.config import get_settings

logger = logging.getLogger("educorner.email")
settings = get_settings()


def send_email_sync(
    to_addresses: List[str],
    subject: str,
    html_body: str,
    text_body: Optional[str] = None,
) -> bool:
    """Send an email via SMTP when configured; otherwise record structured dispatch log."""
    recipients = [addr for addr in to_addresses if addr]
    if not recipients:
        return False

    if not settings.SMTP_HOST:
        logger.info("SMTP not configured; email recorded for %s | subject=%s", recipients, subject)
        return True

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM
    msg["To"] = ", ".join(recipients)
    msg.set_content(text_body or "Please view this message in an HTML-capable email client.")
    msg.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_TLS:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("SMTP dispatch failed for %s: %s", recipients, exc)
        return False
