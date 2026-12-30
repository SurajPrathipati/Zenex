import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger("zenex.email")


def send_email(*, to_email: str, subject: str, body: str) -> None:
    """Send an email via SMTP or log safely to stdout in console/dev mode."""
    if settings.email_backend == "smtp":
        msg = EmailMessage()
        msg["From"] = settings.email_from
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.set_content(body)

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username and settings.smtp_password:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(msg)
        logger.info("Email sent via SMTP to %s (subject=%s)", to_email, subject)
        return

    # Console backend for local development & automated testing
    logger.info(
        "[EMAIL:CONSOLE] to=%s | subject=%s | body=%s",
        to_email,
        subject,
        body.replace("\n", " "),
    )


def send_verification_email(*, to_email: str, token: str) -> None:
    link = f"{settings.frontend_url}/verify-email?token={token}"
    send_email(
        to_email=to_email,
        subject="Verify your Zenex 2.0 email",
        body=(
            f"Welcome to Zenex 2.0!\n\n"
            f"Verify your email address by opening this link (expires in "
            f"{settings.email_verification_ttl_hours} hours):\n{link}\n\n"
            f"If you did not create this account, you can safely ignore this message."
        ),
    )


def send_password_reset_email(*, to_email: str, token: str) -> None:
    link = f"{settings.frontend_url}/reset-password?token={token}"
    send_email(
        to_email=to_email,
        subject="Reset your Zenex 2.0 password",
        body=(
            f"We received a request to reset your Zenex 2.0 password.\n\n"
            f"Use this single-use link (expires in {settings.password_reset_ttl_minutes} minutes):\n"
            f"{link}\n\n"
            f"If you did not request a password reset, no action is required."
        ),
    )
