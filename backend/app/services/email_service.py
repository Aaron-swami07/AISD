import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import urlencode

from app.core.config import ALLOWED_CONSOLE_EMAIL_ENVS, settings

logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    """Raised when an email cannot be delivered or email delivery is misconfigured."""


class EmailService:
    """Modular email delivery service supporting SMTP and dev-only console mode."""

    @staticmethod
    def build_verification_url(verification_token: str) -> str:
        base_url = settings.FRONTEND_VERIFY_EMAIL_URL.strip().rstrip("/")
        query = urlencode({"token": verification_token})
        return f"{base_url}?{query}"

    @classmethod
    def send_verification_email(
        cls,
        *,
        recipient_email: str,
        full_name: str,
        verification_token: str,
        expires_in_minutes: int,
    ) -> None:
        """Deliver university email verification instructions."""
        mode = settings.EMAIL_DELIVERY_MODE.strip().lower()
        app_env = settings.APP_ENV.strip().lower()

        if mode == "console":
            if app_env not in ALLOWED_CONSOLE_EMAIL_ENVS:
                logger.error(
                    "Console email delivery mode is forbidden in APP_ENV=%s.",
                    app_env or "<empty>",
                )
                raise EmailDeliveryError(
                    "Console email delivery mode is only allowed in local development or test environments."
                )

            try:
                from ops.local_console import store_verification
                store_verification(recipient_email=recipient_email,verification_token=verification_token,
                    expires_in_minutes=expires_in_minutes)
            except Exception:
                raise EmailDeliveryError("Protected local verification delivery failed.") from None
            return

        if mode != "smtp":
            logger.error("Unsupported EMAIL_DELIVERY_MODE configured: %s", mode)
            raise EmailDeliveryError("Email delivery mode is invalid.")

        cls._send_via_smtp(
            recipient_email=recipient_email,
            full_name=full_name,
            verification_token=verification_token,
            expires_in_minutes=expires_in_minutes,
        )

    @classmethod
    def _send_via_smtp(
        cls,
        *,
        recipient_email: str,
        full_name: str,
        verification_token: str,
        expires_in_minutes: int,
    ) -> None:
        smtp_host = settings.SMTP_HOST.strip()
        from_email = settings.SMTP_FROM_EMAIL.strip()
        if not smtp_host or not from_email:
            logger.error("SMTP email delivery failed: SMTP_HOST or SMTP_FROM_EMAIL is missing.")
            raise EmailDeliveryError("SMTP email delivery is not configured.")

        verification_url = cls.build_verification_url(verification_token)
        message = EmailMessage()
        message["Subject"] = "Verify your UniSport AI university email"
        message["From"] = f"{settings.SMTP_FROM_NAME} <{from_email}>"
        message["To"] = recipient_email
        message.set_content(
            f"Hello {full_name},\n\n"
            "Welcome to UniSport AI. Please verify your university email address using "
            "the link or verification token below:\n\n"
            f"Verification Link: {verification_url}\n"
            f"Verification Token: {verification_token}\n\n"
            f"This token expires in {expires_in_minutes} minutes and can only be used once.\n"
            "If you did not register for UniSport AI, you can safely ignore this message.\n"
        )

        timeout = settings.SMTP_TIMEOUT_SECONDS
        try:
            if settings.SMTP_USE_SSL:
                with smtplib.SMTP_SSL(smtp_host, settings.SMTP_PORT, timeout=timeout) as smtp:
                    if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                        smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    smtp.send_message(message)
            else:
                with smtplib.SMTP(smtp_host, settings.SMTP_PORT, timeout=timeout) as smtp:
                    if settings.SMTP_USE_TLS:
                        smtp.starttls()
                    if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                        smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    smtp.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            logger.error("SMTP delivery error (%s).", type(exc).__name__)
            raise EmailDeliveryError("Failed to deliver verification email.") from exc

