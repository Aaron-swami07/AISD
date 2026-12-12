import logging
import smtplib
from unittest.mock import MagicMock

import pytest

from app.core.config import settings
from app.services.email_service import EmailDeliveryError, EmailService


@pytest.mark.parametrize("allowed_env", ["development", "dev", "local", "test", " Test "])
def test_console_delivery_allowed_only_in_explicit_non_prod_envs(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    allowed_env: str,
) -> None:
    monkeypatch.setattr(settings, "APP_ENV", allowed_env)
    monkeypatch.setattr(settings, "EMAIL_DELIVERY_MODE", "console")

    with caplog.at_level(logging.INFO, logger="app.services.email_service"):
        EmailService.send_verification_email(
            recipient_email="student@kletech.ac.in",
            full_name="Student",
            verification_token="tok-console-123",
            expires_in_minutes=60,
        )
    assert "[DEV CONSOLE EMAIL]" in caplog.text


@pytest.mark.parametrize("blocked_env", ["production", "prod", "staging", "unknown", ""])
def test_console_delivery_blocked_without_logging_token_in_prohibited_envs(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    blocked_env: str,
) -> None:
    monkeypatch.setattr(settings, "APP_ENV", blocked_env)
    monkeypatch.setattr(settings, "EMAIL_DELIVERY_MODE", "console")

    with caplog.at_level(logging.DEBUG, logger="app.services.email_service"):
        with pytest.raises(EmailDeliveryError):
            EmailService.send_verification_email(
                recipient_email="student@kletech.ac.in",
                full_name="Student",
                verification_token="secret-raw-token-never-log",
                expires_in_minutes=60,
            )

    assert "secret-raw-token-never-log" not in caplog.text


def test_smtp_delivery_rejects_missing_host_or_from_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "EMAIL_DELIVERY_MODE", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "noreply@kletech.ac.in")

    with pytest.raises(EmailDeliveryError, match="not configured"):
        EmailService.send_verification_email(
            recipient_email="student@kletech.ac.in",
            full_name="Student",
            verification_token="tok-123",
            expires_in_minutes=60,
        )


def test_smtp_starttls_and_ssl_paths_and_exception_handling(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(settings, "EMAIL_DELIVERY_MODE", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.kletech.ac.in")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USERNAME", "mailer")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "super-secret-smtp-pw")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "noreply@kletech.ac.in")
    monkeypatch.setattr(settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", False)

    smtp_instance = MagicMock()
    smtp_cm = MagicMock()
    smtp_cm.__enter__.return_value = smtp_instance
    smtp_cm.__exit__.return_value = False
    smtp_cls = MagicMock(return_value=smtp_cm)
    monkeypatch.setattr(smtplib, "SMTP", smtp_cls)

    EmailService.send_verification_email(
        recipient_email="student@kletech.ac.in",
        full_name="Aarav",
        verification_token="tok-starttls",
        expires_in_minutes=60,
    )
    smtp_cls.assert_called_once_with("smtp.kletech.ac.in", 587, timeout=10)
    smtp_instance.starttls.assert_called_once()
    smtp_instance.login.assert_called_once_with("mailer", "super-secret-smtp-pw")
    smtp_instance.send_message.assert_called_once()

    # SSL path
    monkeypatch.setattr(settings, "SMTP_PORT", 465)
    monkeypatch.setattr(settings, "SMTP_USE_TLS", False)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", True)
    ssl_instance = MagicMock()
    ssl_cm = MagicMock()
    ssl_cm.__enter__.return_value = ssl_instance
    ssl_cm.__exit__.return_value = False
    ssl_cls = MagicMock(return_value=ssl_cm)
    monkeypatch.setattr(smtplib, "SMTP_SSL", ssl_cls)

    EmailService.send_verification_email(
        recipient_email="student@kletech.ac.in",
        full_name="Aarav",
        verification_token="tok-ssl",
        expires_in_minutes=60,
    )
    ssl_cls.assert_called_once_with("smtp.kletech.ac.in", 465, timeout=10)
    ssl_instance.login.assert_called_once_with("mailer", "super-secret-smtp-pw")
    ssl_instance.send_message.assert_called_once()

    # SMTPException raises EmailDeliveryError without leaking token or password
    ssl_instance.send_message.side_effect = smtplib.SMTPException("smtp internal error")
    with caplog.at_level(logging.ERROR, logger="app.services.email_service"):
        with pytest.raises(EmailDeliveryError, match="Failed to deliver"):
            EmailService.send_verification_email(
                recipient_email="student@kletech.ac.in",
                full_name="Aarav",
                verification_token="tok-secret-never-log",
                expires_in_minutes=60,
            )
    assert "tok-secret-never-log" not in caplog.text
    assert "super-secret-smtp-pw" not in caplog.text
    assert "SMTPException" in caplog.text

