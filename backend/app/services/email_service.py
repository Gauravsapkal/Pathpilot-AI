import html
import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger("pathpilot.email")

# Test/dev inspection hook when email_transport="console"
_DEV_OUTBOX: list[dict[str, str]] = []

_PUBLIC_WEBMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "icloud.com",
}


def get_dev_outbox() -> list[dict[str, str]]:
    """Return captured console-transport emails (for tests and local debugging)."""
    return list(_DEV_OUTBOX)


def clear_dev_outbox() -> None:
    """Clear captured dev outbox messages."""
    _DEV_OUTBOX.clear()


def _is_public_webmail(address: str) -> bool:
    if "@" not in address:
        return False
    domain = address.rsplit("@", 1)[-1].strip().rstrip(">").lower()
    return domain in _PUBLIC_WEBMAIL_DOMAINS


def _build_html_email(subject: str, body_text: str, action_url: str) -> str:
    safe_subject = html.escape(subject)
    safe_body = html.escape(body_text)
    safe_url = html.escape(action_url, quote=True)
    cta_label = "Reset Password" if "password" in subject.lower() else "Verify Email"
    return (
        "<!doctype html><html><body style=\"font-family:-apple-system,"
        "BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;"
        "background:#f8fafc;color:#0f172a;padding:24px;\">"
        "<div style=\"max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;"
        "border-radius:16px;padding:28px;\">"
        "<p style=\"margin:0 0 8px;font-size:12px;font-weight:700;letter-spacing:.08em;"
        "text-transform:uppercase;color:#4f46e5;\">PathPilot AI</p>"
        f"<h1 style=\"margin:0 0 12px;font-size:20px;line-height:1.3;\">{safe_subject}</h1>"
        "<p style=\"margin:0 0 20px;font-size:15px;line-height:1.6;color:#334155;\">"
        f"{safe_body}</p>"
        f"<p style=\"margin:0 0 20px;\"><a href=\"{safe_url}\" style=\"display:inline-block;"
        "background:#4f46e5;color:#ffffff;text-decoration:none;font-weight:600;"
        f"padding:12px 20px;border-radius:10px;\">{cta_label}</a></p>"
        "<p style=\"margin:0;font-size:12px;line-height:1.5;color:#64748b;word-break:break-all;\">"
        f"If the button does not open, copy and paste this link:<br/>{safe_url}</p>"
        "</div></body></html>"
    )


def _send_via_smtp(
    settings: Settings, to_email: str, subject: str, body_text: str, action_url: str
) -> bool:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.email_from
    msg["To"] = to_email
    msg.set_content(f"{body_text}\n\nLink: {action_url}\n")
    msg.add_alternative(_build_html_email(subject, body_text, action_url), subtype="html")
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8) as server:
            if settings.smtp_user and settings.smtp_password:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        logger.info(
            "Email dispatched via SMTP",
            extra={"extra_data": {"recipient": to_email, "subject": subject}},
        )
        return True
    except Exception as exc:
        logger.error(
            "SMTP delivery failed",
            extra={"extra_data": {"recipient": to_email, "error": str(exc)}},
        )
        return False


def _send_via_resend(
    settings: Settings,
    to_email: str,
    subject: str,
    body_text: str,
    action_url: str,
    *,
    is_fallback: bool = False,
) -> bool:
    if not settings.resend_api_key:
        logger.error("Resend transport enabled without RESEND_API_KEY")
        return False

    sender = settings.resend_from.strip() if settings.resend_from else settings.email_from
    if is_fallback and not settings.resend_from and _is_public_webmail(sender):
        sender = f"{settings.app_name} <onboarding@resend.dev>"

    html_body = _build_html_email(subject, body_text, action_url)

    def _post(from_addr: str) -> httpx.Response:
        return httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {settings.resend_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": from_addr,
                "to": [to_email],
                "subject": subject,
                "text": f"{body_text}\n\nLink: {action_url}\n",
                "html": html_body,
            },
            timeout=8.0,
        )

    try:
        resp = _post(sender)
        if (
            resp.status_code in (403, 422)
            and not settings.resend_from
            and _is_public_webmail(sender)
        ):
            logger.warning(
                "Resend rejected unverified webmail sender; retrying with onboarding@resend.dev",
                extra={"extra_data": {"recipient": to_email, "status": resp.status_code}},
            )
            resp = _post(f"{settings.app_name} <onboarding@resend.dev>")

        if resp.status_code >= 400:
            logger.error(
                "Resend API delivery failed",
                extra={
                    "extra_data": {
                        "recipient": to_email,
                        "status": resp.status_code,
                        "response_body": getattr(resp, "text", "")[:300],
                    }
                },
            )
            return False

        logger.info(
            "Email dispatched via Resend",
            extra={"extra_data": {"recipient": to_email, "subject": subject}},
        )
        return True
    except Exception as exc:
        logger.error(
            "Resend API delivery error",
            extra={"extra_data": {"recipient": to_email, "error": str(exc)}},
        )
        return False


def _send_via_brevo(
    settings: Settings, to_email: str, subject: str, body_text: str, action_url: str
) -> bool:
    if not settings.brevo_api_key:
        logger.error("Brevo transport enabled without BREVO_API_KEY")
        return False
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
                "htmlContent": _build_html_email(subject, body_text, action_url),
            },
            timeout=8.0,
        )
        if resp.status_code >= 400:
            logger.error(
                "Brevo API delivery failed",
                extra={
                    "extra_data": {
                        "recipient": to_email,
                        "status": resp.status_code,
                        "response_body": getattr(resp, "text", "")[:300],
                    }
                },
            )
            return False

        logger.info(
            "Email dispatched via Brevo",
            extra={"extra_data": {"recipient": to_email, "subject": subject}},
        )
        return True
    except Exception as exc:
        logger.error(
            "Brevo API delivery error",
            extra={"extra_data": {"recipient": to_email, "error": str(exc)}},
        )
        return False


def send_transactional_email(to_email: str, subject: str, body_text: str, action_url: str) -> bool:
    """Send verification or password reset email via configured transport with fallback."""
    settings = get_settings()
    if settings.email_transport == "disabled":
        return False

    if settings.email_transport in ("smtp", "resend", "brevo"):
        candidates: list[str] = [settings.email_transport]
        if settings.brevo_api_key and "brevo" not in candidates:
            candidates.append("brevo")
        if settings.resend_api_key and "resend" not in candidates:
            candidates.append("resend")
        if (
            (settings.smtp_user and settings.smtp_password)
            or settings.smtp_host not in ("", "localhost", "127.0.0.1")
        ) and "smtp" not in candidates:
            candidates.append("smtp")

        for idx, transport in enumerate(candidates):
            is_fallback = idx > 0
            if transport == "brevo":
                ok = _send_via_brevo(settings, to_email, subject, body_text, action_url)
            elif transport == "resend":
                ok = _send_via_resend(
                    settings,
                    to_email,
                    subject,
                    body_text,
                    action_url,
                    is_fallback=is_fallback,
                )
            else:
                ok = _send_via_smtp(settings, to_email, subject, body_text, action_url)
            if ok:
                return True

        logger.error(
            "All configured email transports failed",
            extra={"extra_data": {"recipient": to_email, "attempted_transports": candidates}},
        )
        return False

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
    return True
