"""
Sending email over SMTP.

- If SMTP_HOST is empty, emails are only written to the log (handy in
  development and tests, and nothing breaks when no mail server exists).
- Up to 3 attempts with backoff, because mail servers fail temporarily.
- Always called from a background task or job, never inside a request,
  so a slow mail server can't slow down the API.
"""
import logging
import smtplib
import time
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger("app.email")


def send_email(to: str, subject: str, text: str, html: str | None = None) -> bool:
    if not settings.SMTP_HOST:
        logger.info("EMAIL (SMTP not configured, logged only) to=%s subject=%r\n%s", to, subject, text)
        return True

    msg = EmailMessage()
    msg["From"] = settings.EMAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")

    for attempt in range(1, 4):
        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
                if settings.SMTP_TLS:
                    smtp.starttls()
                if settings.SMTP_USER:
                    smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                smtp.send_message(msg)
            logger.info("Email sent to=%s subject=%r", to, subject)
            return True
        except (smtplib.SMTPException, OSError) as exc:
            logger.warning("Email attempt %s/3 to %s failed: %s", attempt, to, exc)
            if attempt < 3:
                time.sleep(2 ** attempt)     # 2s, 4s
    logger.error("Giving up on email to %s (%r)", to, subject)
    return False
