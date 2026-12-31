"""Unit tests for SMTP account-email delivery without sending real mail."""

import pytest

from app.auth import email as email_service


class FakeSMTP:
    instances = []

    def __init__(self, host, port, **kwargs):
        self.host = host
        self.port = port
        self.kwargs = kwargs
        self.started_tls = False
        self.logged_in = None
        self.sent = []
        self.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def ehlo(self):
        return None

    def starttls(self, **kwargs):
        self.started_tls = True

    def login(self, username, password):
        self.logged_in = (username, password)

    def send_message(self, message):
        self.sent.append(message)


def configure_smtp(monkeypatch, **overrides):
    values = {
        "SMTP_HOST": "smtp.example.test",
        "SMTP_PORT": "587",
        "SMTP_FROM_EMAIL": "no-reply@astra.example",
        "SMTP_USERNAME": "astra-user",
        "SMTP_PASSWORD": "smtp-secret",
        "SMTP_USE_SSL": "false",
        "ASTRA_API_PUBLIC_URL": "https://astra.example",
    }
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    FakeSMTP.instances.clear()
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)


def test_verification_email_uses_tls_and_one_time_link(monkeypatch):
    configure_smtp(monkeypatch)

    email_service.send_verification_email("scientist@example.com", "verify-token")

    smtp = FakeSMTP.instances[-1]
    assert smtp.host == "smtp.example.test"
    assert smtp.port == 587
    assert smtp.started_tls is True
    assert smtp.logged_in == ("astra-user", "smtp-secret")
    assert len(smtp.sent) == 1
    message = smtp.sent[0]
    assert message["To"] == "scientist@example.com"
    assert message["From"] == "no-reply@astra.example"
    assert "Verify your ASTRA email" in message["Subject"]
    assert "https://astra.example/auth/verify-email?token=verify-token" in message.get_content()


def test_password_reset_email_uses_reset_endpoint(monkeypatch):
    configure_smtp(monkeypatch)

    email_service.send_password_reset_email("scientist@example.com", "reset-token")

    message = FakeSMTP.instances[-1].sent[0]
    assert "Reset your ASTRA password" in message["Subject"]
    assert "https://astra.example/auth/password-reset?token=reset-token" in message.get_content()


def test_ssl_delivery_does_not_start_plain_smtp_or_tls(monkeypatch):
    configure_smtp(monkeypatch, SMTP_USE_SSL="true", SMTP_PORT="465")
    monkeypatch.setattr(email_service.smtplib, "SMTP_SSL", FakeSMTP)

    email_service.send_verification_email("scientist@example.com", "verify-token")

    smtp = FakeSMTP.instances[-1]
    assert smtp.port == 465
    assert smtp.started_tls is False
    assert len(smtp.sent) == 1


def test_email_delivery_requires_host_sender_and_public_url(monkeypatch):
    for key in ("SMTP_HOST", "SMTP_FROM_EMAIL", "ASTRA_API_PUBLIC_URL"):
        monkeypatch.delenv(key, raising=False)

    assert email_service.email_delivery_configured() is False
    with pytest.raises(email_service.EmailDeliveryError):
        email_service.send_verification_email("scientist@example.com", "verify-token")
