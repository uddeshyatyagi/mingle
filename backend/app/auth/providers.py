import smtplib
import subprocess
from email.message import EmailMessage

from app.core.config import get_settings


class OTPDeliveryProvider:
    def send(self, channel: str, recipient: str, otp: str) -> None:
        raise NotImplementedError


class ConsoleOTPProvider(OTPDeliveryProvider):
    def send(self, channel: str, recipient: str, otp: str) -> None:
        print(f"[Mingle AI development OTP] {channel}: {recipient} -> {otp}")


class SMTPEmailProvider(OTPDeliveryProvider):
    def send(self, channel: str, recipient: str, otp: str) -> None:
        settings = get_settings()
        message = EmailMessage()
        message["Subject"] = "Your Mingle AI sign-in code"
        message["From"] = settings.smtp_from
        message["To"] = recipient
        message.set_content(
            f"Your Mingle AI sign-in code is {otp}. It expires in {settings.otp_ttl_seconds} seconds."
        )
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
            server.starttls()
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)


class TwilioSMSProvider(OTPDeliveryProvider):
    def send(self, channel: str, recipient: str, otp: str) -> None:
        settings = get_settings()
        import base64
        import httpx

        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
        auth = base64.b64encode(
            f"{settings.twilio_account_sid}:{settings.twilio_auth_token}".encode()
        ).decode()
        with httpx.Client(timeout=15) as client:
            response = client.post(
                url,
                data={"From": settings.twilio_from, "To": recipient, "Body": f"Your Mingle AI code is {otp}. It expires in {settings.otp_ttl_seconds} seconds."},
                headers={"Authorization": f"Basic {auth}"},
            )
            response.raise_for_status()


def get_otp_provider(channel: str) -> OTPDeliveryProvider:
    settings = get_settings()
    if channel == "email" and settings.email_provider.lower() == "smtp":
        return SMTPEmailProvider()
    if channel == "phone" and settings.sms_provider.lower() == "twilio":
        return TwilioSMSProvider()
    return ConsoleOTPProvider()
