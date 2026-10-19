import json

import pytest
from urllib.error import URLError
from app.interview.judge0_client import (
    Judge0RequestError,
    get_judge0_submission,
    submit_code_to_judge0

)


class FakeJudge0Response:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return b'{"token": "judge0-submission-token"}'


def test_submit_code_sends_expected_python_payload(
    monkeypatch,
):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["payload"] = json.loads(
            request.data.decode("utf-8")
        )

        return FakeJudge0Response()

    monkeypatch.setenv(
        "JUDGE0_BASE_URL",
        "http://judge0.test:2358",
    )
    monkeypatch.setenv(
        "JUDGE0_REQUEST_TIMEOUT_SECONDS",
        "12",
    )
    monkeypatch.delenv("JUDGE0_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(
        "app.interview.judge0_client.urlopen",
        fake_urlopen,
    )

    token = submit_code_to_judge0(
        language="python",
        source_code="print('AURA')",
    )

    assert token == "judge0-submission-token"
    assert captured["url"] == (
        "http://judge0.test:2358/submissions"
    )
    assert captured["timeout"] == 12
    assert captured["payload"] == {
        "language_id": 71,
        "source_code": "print('AURA')",
    }


def test_submit_code_rejects_unknown_language():
    with pytest.raises(
        Judge0RequestError,
        match="Unsupported Judge0 language",
    ):
        submit_code_to_judge0(
            language="ruby",
            source_code="puts 'AURA'",
        )

class FakeJudge0StatusResponse:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return (
            b'{"stdout":"42\\n","stderr":null,'
            b'"status":{"id":3,"description":"Accepted"}}'
        )


def test_get_submission_reads_judge0_result(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout

        return FakeJudge0StatusResponse()

    monkeypatch.setenv(
        "JUDGE0_BASE_URL",
        "http://judge0.test:2358",
    )
    monkeypatch.setenv(
        "JUDGE0_REQUEST_TIMEOUT_SECONDS",
        "12",
    )
    monkeypatch.delenv("JUDGE0_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(
        "app.interview.judge0_client.urlopen",
        fake_urlopen,
    )

    result = get_judge0_submission(
        "judge0-submission-token",
    )

    assert captured["url"] == (
        "http://judge0.test:2358/submissions/"
        "judge0-submission-token?base64_encoded=false"
    )
    assert captured["timeout"] == 12
    assert result["stdout"] == "42\n"
    assert result["stderr"] is None
    assert result["status"]["id"] == 3

def test_submit_code_reports_unavailable_judge0(monkeypatch):
    monkeypatch.setenv(
        "JUDGE0_BASE_URL",
        "http://judge0.test:2358",
    )
    monkeypatch.setattr(
        "app.interview.judge0_client.urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            URLError("connection refused")
        ),
    )

    with pytest.raises(
        Judge0RequestError,
        match="Judge0 is unavailable",
    ):
        submit_code_to_judge0(
            language="python",
            source_code="print('AURA')",
        )