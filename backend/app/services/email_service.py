import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import get_settings

logger = logging.getLogger("pathpilot.email")

# Test/dev inspection hook when email_transport="console"
_DEV_OUTBOX: list[dict[str, str]] = []


def get_dev_outbox() -> list[dict[str, str]]:
    """Return captured console-transport emails (for tests and local debugging)."""
    return list(_DEV_OUTBOX)


def clear_dev_outbox() -> None:
    """Clear captured dev outbox messages."""
    _DEV_OUTBOX.clear()


def send_transactional_email(to_email: str, subject: str, body_text: str, action_url: str) -> None:
    """Send verification or password reset email via configured transport."""
    settings = get_settings()
    if settings.email_transport == "disabled":
        return

    if settings.email_transport == "smtp":
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.email_from
        msg["To"] = to_email
        msg.set_content(f"{body_text}\n\nLink: {action_url}\n")
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as server:
                if settings.smtp_user and settings.smtp_password:
                    server.starttls()
                    server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
        except Exception as exc:
            logger.error(
                "SMTP delivery failed",
                extra={"extra_data": {"recipient": to_email, "error": str(exc)}},
            )
        return

    if settings.email_transport == "resend":
        if not settings.resend_api_key:
            logger.error("Resend transport enabled without RESEND_API_KEY")
            return
        try:
            resp = httpx.post(
                "https://api.resend.com/emails",
                headers={
                    "Authorization": f"Bearer {settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": settings.email_from,
                    "to": [to_email],
                    "subject": subject,
                    "text": f"{body_text}\n\nLink: {action_url}\n",
                },
                timeout=8.0,
            )
            if resp.status_code >= 400:
                logger.error(
                    "Resend API delivery failed",
                    extra={"extra_data": {"recipient": to_email, "status": resp.status_code}},
                )
        except Exception as exc:
            logger.error(
                "Resend API delivery error",
                extra={"extra_data": {"recipient": to_email, "error": str(exc)}},
            )
        return

    if settings.email_transport == "brevo":
        if not settings.brevo_api_key:
            logger.error("Brevo transport enabled without BREVO_API_KEY")
            return
        try:
            resp = httpx.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={
                    "api-key": settings.brevo_api_key,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json={
                    "sender": {"name": settings.app_name, "email": settings.email_from},
                    "to": [{"email": to_email}],
                    "subject": subject,
                    "textContent": f"{body_text}\n\nLink: {action_url}\n",
                },
                timeout=8.0,
            )
            if resp.status_code >= 400:
                logger.error(
                    "Brevo API delivery failed",
                    extra={"extra_data": {"recipient": to_email, "status": resp.status_code}},
                )
        except Exception as exc:
            logger.error(
                "Brevo API delivery error",
                extra={"extra_data": {"recipient": to_email, "error": str(exc)}},
            )
        return

    # Console transport (development/test): never emit raw token in production
    _DEV_OUTBOX.append(
        {"to": to_email, "subject": subject, "body": body_text, "action_url": action_url}
    )
    if settings.app_env == "development":
        logger.info(
            "Dev email dispatched",
            extra={
                "extra_data": {
                    "recipient": to_email,
                    "subject": subject,
                    "action_url": action_url,
                }
            },
        )
    else:
        logger.info(
            "Email dispatched",
            extra={"extra_data": {"recipient": to_email, "subject": subject}},
        )
