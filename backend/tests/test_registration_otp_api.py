import smtplib
from datetime import datetime, timedelta, timezone

from app.models.registration_otp import RegistrationOtp
from app.models.user import User


def registration_payload(email: str = "otp-candidate@example.com") -> dict:
    return {
        "full_name": "OTP Candidate",
        "email": email,
        "password": "SecurePass123!",
    }


def require_otp(monkeypatch, sent_codes: list[tuple[str, str]]) -> None:
    monkeypatch.setenv("EMAIL_OTP_REQUIRED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "otp-test-secret")
    monkeypatch.setattr(
        "app.api.auth.send_registration_otp",
        lambda email, code: sent_codes.append((email, code)),
    )


def test_registration_requires_email_otp_then_creates_candidate(
    client,
    db_session,
    monkeypatch,
):
    sent_codes: list[tuple[str, str]] = []
    require_otp(monkeypatch, sent_codes)

    start_response = client.post(
        "/api/v1/auth/register",
        json=registration_payload(),
    )

    assert start_response.status_code == 202
    assert start_response.json()["verification_required"] is True
    assert sent_codes[0][0] == "otp-candidate@example.com"
    assert db_session.query(User).filter_by(
        email="otp-candidate@example.com"
    ).first() is None
    assert db_session.query(RegistrationOtp).filter_by(
        email="otp-candidate@example.com"
    ).one()

    verify_response = client.post(
        "/api/v1/auth/register/verify",
        json={"email": sent_codes[0][0], "code": sent_codes[0][1]},
    )

    assert verify_response.status_code == 201
    assert verify_response.json()["email"] == "otp-candidate@example.com"
    assert verify_response.json()["full_name"] == "OTP Candidate"
    assert db_session.query(RegistrationOtp).filter_by(
        email="otp-candidate@example.com"
    ).first() is None

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "otp-candidate@example.com",
            "password": "SecurePass123!",
        },
    )
    assert login_response.status_code == 200


def test_invalid_otp_is_counted_without_creating_account(
    client,
    db_session,
    monkeypatch,
):
    sent_codes: list[tuple[str, str]] = []
    require_otp(monkeypatch, sent_codes)
    client.post("/api/v1/auth/register", json=registration_payload())

    response = client.post(
        "/api/v1/auth/register/verify",
        json={"email": "otp-candidate@example.com", "code": "000000"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The verification code is invalid or expired."
    challenge = db_session.query(RegistrationOtp).filter_by(
        email="otp-candidate@example.com"
    ).one()
    assert challenge.failed_attempts == 1
    assert db_session.query(User).filter_by(
        email="otp-candidate@example.com"
    ).first() is None


def test_expired_otp_is_deleted_and_rejected(client, db_session, monkeypatch):
    sent_codes: list[tuple[str, str]] = []
    require_otp(monkeypatch, sent_codes)
    client.post("/api/v1/auth/register", json=registration_payload())
    challenge = db_session.query(RegistrationOtp).filter_by(
        email="otp-candidate@example.com"
    ).one()
    challenge.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.commit()

    response = client.post(
        "/api/v1/auth/register/verify",
        json={"email": "otp-candidate@example.com", "code": sent_codes[0][1]},
    )

    assert response.status_code == 400
    assert db_session.query(RegistrationOtp).filter_by(
        email="otp-candidate@example.com"
    ).first() is None
    assert db_session.query(User).filter_by(
        email="otp-candidate@example.com"
    ).first() is None


def test_registration_mail_failure_does_not_leave_otp_challenge(
    client,
    db_session,
    monkeypatch,
    caplog,
):
    monkeypatch.setenv("EMAIL_OTP_REQUIRED", "true")
    monkeypatch.setenv("JWT_SECRET_KEY", "otp-test-secret")

    def fail_to_send(email: str, code: str) -> None:
        raise smtplib.SMTPAuthenticationError(
            535,
            b"authentication failed; do-not-log-this-secret",
        )

    monkeypatch.setattr("app.api.auth.send_registration_otp", fail_to_send)

    response = client.post(
        "/api/v1/auth/register",
        json=registration_payload(),
    )

    assert response.status_code == 503
    assert "stage=email_send" in caplog.text
    assert "error_type=SMTPAuthenticationError" in caplog.text
    assert "smtp_code=535" in caplog.text
    assert "do-not-log-this-secret" not in caplog.text
    assert db_session.query(RegistrationOtp).filter_by(
        email="otp-candidate@example.com"
    ).first() is None
    assert db_session.query(User).filter_by(
        email="otp-candidate@example.com"
    ).first() is None


def test_existing_account_registration_does_not_send_otp(
    client,
    monkeypatch,
):
    sent_codes: list[tuple[str, str]] = []
    require_otp(monkeypatch, sent_codes)
    monkeypatch.setenv("EMAIL_OTP_REQUIRED", "false")
    existing = registration_payload()
    assert client.post("/api/v1/auth/register", json=existing).status_code == 201
    monkeypatch.setenv("EMAIL_OTP_REQUIRED", "true")

    response = client.post("/api/v1/auth/register", json=existing)

    assert response.status_code == 202
    assert response.json()["verification_required"] is True
    assert sent_codes == []


def test_registration_otp_email_send_limit_is_enforced(client, monkeypatch):
    sent_codes: list[tuple[str, str]] = []
    require_otp(monkeypatch, sent_codes)

    responses = [
        client.post("/api/v1/auth/register", json=registration_payload())
        for _ in range(6)
    ]

    assert [response.status_code for response in responses] == [
        202, 202, 202, 202, 202, 429
    ]
    assert len(sent_codes) == 5
