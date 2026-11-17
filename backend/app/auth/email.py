import json
import os
import smtplib
import ssl
from email.message import EmailMessage
from urllib.request import Request, urlopen


class EmailDeliveryConfigurationError(RuntimeError):
    pass


def _send_via_brevo_api(
    *, api_key: str, from_email: str, email: str, code: str,
    subject: str, action: str,
) -> None:
    request = Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(
            {
                "sender": {"name": "AURA", "email": from_email},
                "to": [{"email": email}],
                "subject": subject,
                "textContent": (
                    f"Use this code to {action} your AURA account:\n\n"
                    f"{code}\n\n"
                    "This code expires in 10 minutes and can only be used once. "
                    "If you did not request it, you can ignore this email."
                ),
            }
        ).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=10) as response:
        if response.status not in (200, 201, 202):
            raise RuntimeError("Brevo API returned an unexpected status")


def _smtp_settings() -> tuple[str, int, str, str, str, bool]:
    host = os.getenv("SMTP_HOST", "").strip()
    username = os.getenv("SMTP_USERNAME", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    from_email = os.getenv("SMTP_FROM_EMAIL", "").strip()
    use_ssl = os.getenv("SMTP_USE_SSL", "false").strip().lower() in {
        "1", "true", "yes", "on"
    }
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError as exc:
        raise EmailDeliveryConfigurationError("SMTP_PORT must be an integer") from exc

    if not host or not username or not password or not from_email or not 1 <= port <= 65535:
        raise EmailDeliveryConfigurationError(
            "Email delivery is not configured. Set SMTP_HOST, SMTP_PORT, "
            "SMTP_USERNAME, SMTP_PASSWORD, and SMTP_FROM_EMAIL."
        )
    return host, port, username, password, from_email, use_ssl


def _send_otp(email: str, code: str, *, subject: str, action: str) -> None:
    api_key = os.getenv("BREVO_API_KEY", "").strip()
    from_email = os.getenv("SMTP_FROM_EMAIL", "").strip()
    if api_key:
        if not from_email:
            raise EmailDeliveryConfigurationError(
                "SMTP_FROM_EMAIL must be set to a verified Brevo sender."
            )
        _send_via_brevo_api(
            api_key=api_key,
            from_email=from_email,
            email=email,
            code=code,
            subject=subject,
            action=action,
        )
        return

    host, port, username, password, from_email, use_ssl = _smtp_settings()
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = from_email
    message["To"] = email
    message.set_content(
        f"Use this code to {action} your AURA account:\n\n"
        f"{code}\n\n"
        "This code expires in 10 minutes and can only be used once. "
        "If you did not request it, you can ignore this email."
    )

    if use_ssl:
        smtp_connection = smtplib.SMTP_SSL(
            host,
            port,
            timeout=10,
            context=ssl.create_default_context(),
        )
    else:
        smtp_connection = smtplib.SMTP(host, port, timeout=10)

    with smtp_connection as smtp:
        if not use_ssl:
            smtp.ehlo()
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
        smtp.login(username, password)
        smtp.send_message(message)


def send_registration_otp(email: str, code: str) -> None:
    _send_otp(email, code, subject="Your AURA verification code", action="verify")


def send_password_reset_otp(email: str, code: str) -> None:
    _send_otp(
        email,
        code,
        subject="Your AURA password reset code",
        action="reset the password for",
    )
