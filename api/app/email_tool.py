import smtplib
from email.message import EmailMessage

from app.config import settings


class EmailToolError(Exception):
    pass


def send_email(*, to: str, reply_to: str, subject: str, body: str) -> None:
    """Tool used by the AI agent to send routed email through SMTP."""
    message = EmailMessage()
    message["From"] = settings.app_from_email
    message["To"] = to
    message["Reply-To"] = reply_to
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.send_message(message)
    except Exception as exc:
        raise EmailToolError(f"Failed to send email through SMTP: {exc}") from exc