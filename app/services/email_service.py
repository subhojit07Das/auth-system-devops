import smtplib
from email.message import EmailMessage

from app.core.config import settings
from app.core.security import create_verification_token

def _send(message: EmailMessage) -> None:
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
        if settings.SMTP_USER:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)

        server.send_message(message)

def _build(to_email: str, subject: str, body: str) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.EMAIL_FROM
    message["To"] = to_email
    message.set_content(body)

    return message

def send_verification_email(to_email: str, full_name: str, user_id: int) -> None:
    token = create_verification_token(str(user_id))
    link = f"{settings.BASE_URL}/verify?token={token}"
    body = (
        f"Hi {full_name},\n\n"
        f"Please verify your email by opening this link:\n{link}\n\n"
        "This link is valid for 24 hours."
    )

    _send(_build(to_email, "Verify your email", body))

def send_reset_email(to_email: str, full_name: str, token: str) -> None:
    link = f"{settings.BASE_URL}/reset-password?token={token}"
    body = (
        f"Hi {full_name},\n\n"
        f"Someone asked to reset your password. Open this link to choose a new one:\n{link}\n\n"
        "This link works for 30 minutes and only once.\n"
        "If this was not you, ignore this email. Your password stays the same."
    )
    _send(_build(to_email, "Reset your password", body))
    
