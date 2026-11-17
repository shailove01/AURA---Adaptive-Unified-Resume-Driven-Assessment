from datetime import datetime, timedelta, timezone

from app.models.college import College
from app.models.password_reset_otp import PasswordResetOtp
from app.models.user import User
from app.core.security import hash_password, verify_password
from app.core.rate_limit import limiter


def make_account(db_session, *, email: str, is_admin: bool = False, is_faculty: bool = False, is_platform_owner: bool = False, is_active: bool = True) -> User:
    college = db_session.query(College).filter_by(slug="aura-workspace").one()
    account = User(
        college_id=college.id,
        email=email,
        full_name="Test Account",
        password_hash=hash_password("OldPassword123!"),
        is_admin=is_admin,
        is_faculty=is_faculty,
        is_platform_owner=is_platform_owner,
        is_active=is_active,
    )
    db_session.add(account)
    db_session.commit()
    return account


def setup_reset_delivery(monkeypatch, sent_codes: list[tuple[str, str]]) -> None:
    monkeypatch.setenv("JWT_SECRET_KEY", "candidate-reset-test-secret")
    monkeypatch.setattr(
        "app.api.auth.send_password_reset_otp",
        lambda email, code: sent_codes.append((email, code)),
    )


def request_reset(client, email: str):
    return client.post("/api/v1/auth/password-reset/request", json={"email": email})


def test_candidate_can_reset_password_with_email_code_and_code_is_one_time(
    client, db_session, monkeypatch
):
    account = make_account(db_session, email="candidate-reset@example.com")
    sent_codes: list[tuple[str, str]] = []
    setup_reset_delivery(monkeypatch, sent_codes)

    response = request_reset(client, "CANDIDATE-RESET@example.com")

    assert response.status_code == 202
    assert "If an active candidate account exists" in response.json()["message"]
    assert sent_codes[0][0] == "candidate-reset@example.com"
    challenge = db_session.query(PasswordResetOtp).one()
    assert challenge.otp_digest != sent_codes[0][1]

    reset = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "email": "candidate-reset@example.com",
            "code": sent_codes[0][1],
            "new_password": "NewCandidatePass456!",
        },
    )
    assert reset.status_code == 200
    db_session.refresh(account)
    assert verify_password("NewCandidatePass456!", account.password_hash)
    assert db_session.query(PasswordResetOtp).count() == 0
    assert client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "email": "candidate-reset@example.com",
            "code": sent_codes[0][1],
            "new_password": "AnotherPassword456!",
        },
    ).status_code == 400
    assert client.post(
        "/api/v1/auth/login",
        json={"email": account.email, "password": "NewCandidatePass456!"},
    ).status_code == 200


def test_reset_request_is_generic_for_unknown_and_non_candidate_accounts(
    client, db_session, monkeypatch
):
    make_account(db_session, email="admin-reset@example.com", is_admin=True)
    make_account(db_session, email="faculty-reset@example.com", is_faculty=True)
    make_account(db_session, email="owner-reset@example.com", is_platform_owner=True)
    make_account(db_session, email="inactive-reset@example.com", is_active=False)
    sent_codes: list[tuple[str, str]] = []
    setup_reset_delivery(monkeypatch, sent_codes)

    responses = [
        request_reset(client, email)
        for email in (
            "unknown-reset@example.com",
            "admin-reset@example.com",
            "faculty-reset@example.com",
            "owner-reset@example.com",
            "inactive-reset@example.com",
        )
    ]

    assert [response.status_code for response in responses] == [202] * 5
    assert len({response.json()["message"] for response in responses}) == 1
    assert sent_codes == []
    assert db_session.query(PasswordResetOtp).count() == 0


def test_wrong_reset_codes_are_counted_and_locked_after_five(
    client, db_session, monkeypatch
):
    make_account(db_session, email="candidate-attempts@example.com")
    sent_codes: list[tuple[str, str]] = []
    setup_reset_delivery(monkeypatch, sent_codes)
    request_reset(client, "candidate-attempts@example.com")

    results = [
        client.post(
            "/api/v1/auth/password-reset/confirm",
            json={
                "email": "candidate-attempts@example.com",
                "code": "000000" if sent_codes[0][1] != "000000" else "000001",
                "new_password": "NewCandidatePass456!",
            },
        )
        for _ in range(5)
    ]

    assert [response.status_code for response in results] == [400, 400, 400, 400, 429]
    challenge = db_session.query(PasswordResetOtp).one()
    assert challenge.failed_attempts == 5
    assert client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"email": challenge.email, "code": sent_codes[0][1], "new_password": "NewCandidatePass456!"},
    ).status_code == 429


def test_expired_reset_code_is_removed_and_rejected(client, db_session, monkeypatch):
    make_account(db_session, email="candidate-expired@example.com")
    sent_codes: list[tuple[str, str]] = []
    setup_reset_delivery(monkeypatch, sent_codes)
    request_reset(client, "candidate-expired@example.com")
    challenge = db_session.query(PasswordResetOtp).one()
    challenge.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.commit()

    response = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"email": challenge.email, "code": sent_codes[0][1], "new_password": "NewCandidatePass456!"},
    )

    assert response.status_code == 400
    assert db_session.query(PasswordResetOtp).count() == 0


def test_password_reset_request_caps_email_sends(client, db_session, monkeypatch):
    make_account(db_session, email="candidate-cap@example.com")
    sent_codes: list[tuple[str, str]] = []
    setup_reset_delivery(monkeypatch, sent_codes)

    responses = []
    for _ in range(6):
        # Isolate the persisted per-email cap from the independent IP rate limit.
        limiter.reset()
        responses.append(request_reset(client, "candidate-cap@example.com"))

    assert [response.status_code for response in responses] == [202] * 6
    assert len(sent_codes) == 5
    assert db_session.query(PasswordResetOtp).one().send_count == 5


def test_mail_delivery_failure_keeps_generic_response_and_no_challenge(
    client, db_session, monkeypatch, caplog
):
    make_account(db_session, email="candidate-mail-fail@example.com")
    monkeypatch.setenv("JWT_SECRET_KEY", "candidate-reset-test-secret")

    def fail_to_send(email: str, code: str) -> None:
        raise RuntimeError("provider failure with secret-looking content")

    monkeypatch.setattr("app.api.auth.send_password_reset_otp", fail_to_send)
    response = request_reset(client, "candidate-mail-fail@example.com")

    assert response.status_code == 202
    assert "If an active candidate account exists" in response.json()["message"]
    assert "secret-looking content" not in caplog.text
    assert db_session.query(PasswordResetOtp).count() == 0
