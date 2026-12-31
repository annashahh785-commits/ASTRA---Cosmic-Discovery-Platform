"""Provider-neutral SMTP delivery for account verification and recovery."""

import os
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import quote, urlsplit


def email_delivery_configured() -> bool:
    return all(
        os.getenv(name)
        for name in ("SMTP_HOST", "SMTP_FROM_EMAIL", "ASTRA_API_PUBLIC_URL")
    )


class EmailDeliveryError(RuntimeError):
    """Raised when account email cannot be delivered."""


def _send_account_email(*, recipient: str, subject: str, title: str, token: str) -> None:
    host = os.getenv("SMTP_HOST")
    sender = os.getenv("SMTP_FROM_EMAIL")
    public_url = os.getenv("ASTRA_API_PUBLIC_URL", "").rstrip("/")
    if not host or not sender or not public_url:
        raise EmailDeliveryError("Account email delivery is not configured.")
    parsed_public_url = urlsplit(public_url)
    local_test_origin = (
        os.getenv("ASTRA_ENVIRONMENT", "production" if os.getenv("VERCEL") else "development").lower() != "production"
        and parsed_public_url.scheme == "http"
        and parsed_public_url.hostname in {"localhost", "127.0.0.1"}
    )
    if (
        (parsed_public_url.scheme != "https" and not local_test_origin)
        or not parsed_public_url.hostname
        or parsed_public_url.username
        or parsed_public_url.password
        or parsed_public_url.query
        or parsed_public_url.fragment
    ):
        raise EmailDeliveryError("Account email links must use HTTPS outside local development.")

    port = int(os.getenv("SMTP_PORT", "587"))
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    use_ssl = os.getenv("SMTP_USE_SSL", "false").lower() == "true"
    action_url = f"{public_url}/auth/verify-email#token={quote(token)}" if subject == "Verify your ASTRA email" else f"{public_url}/auth/password-reset#token={quote(token)}"

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        f"{title}\n\nOpen this link to continue:\n{action_url}\n\n"
        "If you did not request this, you can ignore this email. "
        "This link is time-limited and can only be used once."
    )

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=15) as smtp:
                if username:
                    smtp.login(username, password or "")
                smtp.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=15) as smtp:
                smtp.ehlo()
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
                if username:
                    smtp.login(username, password or "")
                smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise EmailDeliveryError("Account email could not be delivered.") from exc


def send_verification_email(recipient: str, token: str) -> None:
    _send_account_email(
        recipient=recipient,
        subject="Verify your ASTRA email",
        title="Welcome to ASTRA. Confirm your email address to activate your account.",
        token=token,
    )


def send_password_reset_email(recipient: str, token: str) -> None:
    _send_account_email(
        recipient=recipient,
        subject="Reset your ASTRA password",
        title="A password reset was requested for your ASTRA account.",
        token=token,
    )
