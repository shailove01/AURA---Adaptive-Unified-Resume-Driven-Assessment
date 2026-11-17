import json

from app.auth.email import send_password_reset_otp, send_registration_otp


class _SuccessfulApiResponse:
    status = 201

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def test_registration_otp_uses_brevo_https_api_when_api_key_is_configured(
    monkeypatch,
):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["api_key"] = request.get_header("Api-key")
        captured["timeout"] = timeout
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return _SuccessfulApiResponse()

    monkeypatch.setenv("BREVO_API_KEY", "test-brevo-api-key")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "verified@example.com")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_USERNAME", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)
    monkeypatch.setattr("app.auth.email.urlopen", fake_urlopen)

    send_registration_otp("candidate@example.com", "123456")

    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    assert captured["api_key"] == "test-brevo-api-key"
    assert captured["timeout"] == 10
    assert captured["payload"]["sender"] == {
        "name": "AURA",
        "email": "verified@example.com",
    }
    assert captured["payload"]["to"] == [{"email": "candidate@example.com"}]
    assert "123456" in captured["payload"]["textContent"]


def test_candidate_password_reset_uses_brevo_transactional_email(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return _SuccessfulApiResponse()

    monkeypatch.setenv("BREVO_API_KEY", "test-brevo-api-key")
    monkeypatch.setenv("SMTP_FROM_EMAIL", "verified@example.com")
    monkeypatch.setattr("app.auth.email.urlopen", fake_urlopen)

    send_password_reset_otp("candidate@example.com", "654321")

    assert captured["payload"]["subject"] == "Your AURA password reset code"
    assert captured["payload"]["to"] == [{"email": "candidate@example.com"}]
    assert "654321" in captured["payload"]["textContent"]
    assert "reset the password" in captured["payload"]["textContent"]
