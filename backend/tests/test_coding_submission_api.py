from app.interview.judge0_client import Judge0RequestError

def auth_headers(
    client,
    email: str = "coding@example.com",
) -> dict:
    password = "SecurePass123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Coding Candidate",
            "email": email,
            "password": password,
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )
    assert login_response.status_code == 200

    return {
        "Authorization": (
            f"Bearer {login_response.json()['access_token']}"
        )
    }


def create_interview(client, headers: dict) -> str:
    response = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "role": "BACKEND DEVELOPER",
            "difficulty": "INTERMEDIATE",
        },
    )

    assert response.status_code == 200
    assert response.json()["coding_required"] is True

    return response.json()["id"]


def move_to_coding_stage(
    client,
    headers: dict,
    interview_id: str,
) -> None:
    for next_stage in [
        "DEVICE_CHECK",
        "INTRODUCTION",
        "RESUME_DISCUSSION",
        "TECHNICAL",
        "CODING",
    ]:
        response = client.patch(
            f"/api/v1/interviews/{interview_id}/stage",
            headers=headers,
            json={"next_stage": next_stage},
        )

        assert response.status_code == 200


def create_turn(client, headers: dict, interview_id: str) -> str:
    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={
            "question_text": (
                "Write a Python function that returns "
                "the sum of two integers."
            )
        },
    )

    assert response.status_code == 200

    return response.json()["id"]


def test_code_submission_is_rejected_outside_coding_stage(client):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_response = client.patch(
        f"/api/v1/interviews/{interview_id}/stage",
        headers=headers,
        json={"next_stage": "DEVICE_CHECK"},
    )
    assert move_response.status_code == 200

    turn_id = create_turn(client, headers, interview_id)

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('hello')",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Code can only be submitted during the CODING stage"
    )


def test_coding_submission_is_saved_as_pending(client):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(
        client,
        headers,
        interview_id,
    )

    turn_id = create_turn(
        client,
        headers,
        interview_id,
    )

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": (
                "def add(a, b):\n"
                "    return a + b\n"
            ),
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["interview_id"] == interview_id
    assert body["turn_id"] == turn_id
    assert body["language"] == "python"
    assert body["execution_status"] == "PENDING"
    assert body["stdout"] is None
    assert body["stderr"] is None
    assert body["score"] is None


def test_unsupported_coding_language_is_rejected(client):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(
        client,
        headers,
        interview_id,
    )

    turn_id = create_turn(
        client,
        headers,
        interview_id,
    )

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions",
        headers=headers,
        json={
            "language": "ruby",
            "source_code": "puts 'hello'",
        },
    )

    assert response.status_code == 422

def test_other_user_cannot_submit_code_for_another_users_turn(client):
    owner_headers = auth_headers(
        client,
        email="coding-owner@example.com",
    )
    intruder_headers = auth_headers(
        client,
        email="coding-intruder@example.com",
    )

    interview_id = create_interview(client, owner_headers)

    move_to_coding_stage(
        client,
        owner_headers,
        interview_id,
    )

    turn_id = create_turn(
        client,
        owner_headers,
        interview_id,
    )

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions",
        headers=intruder_headers,
        json={
            "language": "python",
            "source_code": "print('unauthorized attempt')",
        },
    )

    assert response.status_code == 404

def test_owner_can_get_own_coding_submission(client):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(
        client,
        headers,
        interview_id,
    )

    turn_id = create_turn(
        client,
        headers,
        interview_id,
    )

    create_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('submission status')",
        },
    )
    assert create_response.status_code == 200

    submission_id = create_response.json()["id"]

    get_response = client.get(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions/{submission_id}",
        headers=headers,
    )

    assert get_response.status_code == 200

    body = get_response.json()

    assert body["id"] == submission_id
    assert body["interview_id"] == interview_id
    assert body["turn_id"] == turn_id
    assert body["execution_status"] == "PENDING"

def test_other_user_cannot_get_coding_submission(client):
    owner_headers = auth_headers(
        client,
        email="submission-owner@example.com",
    )
    intruder_headers = auth_headers(
        client,
        email="submission-intruder@example.com",
    )

    interview_id = create_interview(client, owner_headers)

    move_to_coding_stage(
        client,
        owner_headers,
        interview_id,
    )

    turn_id = create_turn(
        client,
        owner_headers,
        interview_id,
    )

    create_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions",
        headers=owner_headers,
        json={
            "language": "python",
            "source_code": "print('private submission')",
        },
    )
    assert create_response.status_code == 200

    submission_id = create_response.json()["id"]

    response = client.get(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions/{submission_id}",
        headers=intruder_headers,
    )

    assert response.status_code == 404

def test_pending_submission_can_be_sent_to_judge0(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(
        client,
        headers,
        interview_id,
    )

    turn_id = create_turn(
        client,
        headers,
        interview_id,
    )

    create_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('run me safely')",
        },
    )
    assert create_response.status_code == 200

    submission_id = create_response.json()["id"]

    captured = {}

    def fake_submit_code_to_judge0(
        language: str,
        source_code: str,
    ) -> str:
        captured["language"] = language
        captured["source_code"] = source_code

        return "judge0-test-token"

    monkeypatch.setattr(
        "app.interview.service.submit_code_to_judge0",
        fake_submit_code_to_judge0,
    )

    execute_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions/"
        f"{submission_id}/execute",
        headers=headers,
    )

    assert execute_response.status_code == 200

    body = execute_response.json()

    assert body["id"] == submission_id
    assert body["execution_status"] == "RUNNING"
    assert captured == {
        "language": "python",
        "source_code": "print('run me safely')",
    }

def test_running_submission_cannot_be_executed_twice(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(
        client,
        headers,
        interview_id,
    )

    turn_id = create_turn(
        client,
        headers,
        interview_id,
    )

    create_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('only run once')",
        },
    )
    assert create_response.status_code == 200

    submission_id = create_response.json()["id"]

    call_count = 0

    def fake_submit_code_to_judge0(
        language: str,
        source_code: str,
    ) -> str:
        nonlocal call_count
        call_count += 1

        return "judge0-single-run-token"

    monkeypatch.setattr(
        "app.interview.service.submit_code_to_judge0",
        fake_submit_code_to_judge0,
    )

    first_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions/"
        f"{submission_id}/execute",
        headers=headers,
    )

    assert first_response.status_code == 200
    assert first_response.json()["execution_status"] == "RUNNING"

    second_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/submissions/"
        f"{submission_id}/execute",
        headers=headers,
    )

    assert second_response.status_code == 409
    assert second_response.json()["detail"] == (
        "Only a PENDING submission can be executed"
    )
    assert call_count == 1

def test_running_submission_refreshes_to_success(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(client, headers, interview_id)
    turn_id = create_turn(client, headers, interview_id)

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('AURA runner works')",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    monkeypatch.setattr(
        "app.interview.service.submit_code_to_judge0",
        lambda **kwargs: "judge0-test-token",
    )

    execute_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/execute",
        headers=headers,
    )
    assert execute_response.status_code == 200
    assert execute_response.json()["execution_status"] == "RUNNING"

    monkeypatch.setattr(
        "app.interview.service.get_judge0_submission",
        lambda token: {
            "stdout": "AURA runner works\n",
            "stderr": None,
            "status": {
                "id": 3,
                "description": "Accepted",
            },
        },
    )

    refresh_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/refresh",
        headers=headers,
    )

    assert refresh_response.status_code == 200

    body = refresh_response.json()
    assert body["execution_status"] == "SUCCEEDED"
    assert body["stdout"] == "AURA runner works\n"
    assert body["stderr"] is None

def test_running_submission_refreshes_to_failure(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(client, headers, interview_id)
    turn_id = create_turn(client, headers, interview_id)

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print(unknown_variable)",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    monkeypatch.setattr(
        "app.interview.service.submit_code_to_judge0",
        lambda **kwargs: "judge0-failure-token",
    )

    execute_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/execute",
        headers=headers,
    )
    assert execute_response.status_code == 200

    monkeypatch.setattr(
        "app.interview.service.get_judge0_submission",
        lambda token: {
            "stdout": None,
            "stderr": "NameError: name 'unknown_variable' is not defined\n",
            "status": {
                "id": 11,
                "description": "Runtime Error",
            },
        },
    )

    refresh_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/refresh",
        headers=headers,
    )

    assert refresh_response.status_code == 200

    body = refresh_response.json()
    assert body["execution_status"] == "FAILED"
    assert body["stdout"] is None
    assert "NameError" in body["stderr"]

def test_pending_submission_cannot_be_refreshed(client):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(client, headers, interview_id)
    turn_id = create_turn(client, headers, interview_id)

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('not executed yet')",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/refresh",
        headers=headers,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Only a RUNNING submission can be refreshed"
    )

def test_execute_returns_503_when_judge0_is_unavailable(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(client, headers, interview_id)
    turn_id = create_turn(client, headers, interview_id)

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('AURA')",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    def unavailable_runner(**kwargs):
        raise Judge0RequestError("Judge0 is unavailable")

    monkeypatch.setattr(
        "app.interview.service.submit_code_to_judge0",
        unavailable_runner,
    )

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/execute",
        headers=headers,
    )

    assert response.status_code == 503
    status_response = client.get(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}",
        headers=headers,
    )

    assert status_response.status_code == 200
    assert status_response.json()["execution_status"] == "PENDING"
    assert response.json()["detail"] == (
    "Code execution service is unavailable")

def test_refresh_returns_503_when_judge0_is_unavailable(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(client, headers, interview_id)
    turn_id = create_turn(client, headers, interview_id)

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('AURA')",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    monkeypatch.setattr(
        "app.interview.service.submit_code_to_judge0",
        lambda **kwargs: "judge0-outage-token",
    )

    execute_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/execute",
        headers=headers,
    )
    assert execute_response.status_code == 200

    def unavailable_runner(token):
        raise Judge0RequestError("Judge0 is unavailable")

    monkeypatch.setattr(
        "app.interview.service.get_judge0_submission",
        unavailable_runner,
    )

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/refresh",
        headers=headers,
    )

    assert response.status_code == 503
    status_response = client.get(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}",
        headers=headers,
    )

    assert status_response.status_code == 200
    assert status_response.json()["execution_status"] == "RUNNING"
    assert response.json()["detail"] == (
        "Code execution service is unavailable"
    )

def test_refresh_keeps_submission_running_when_judge0_is_processing(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(client, headers, interview_id)
    turn_id = create_turn(client, headers, interview_id)

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('processing')",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    monkeypatch.setattr(
        "app.interview.service.submit_code_to_judge0",
        lambda **kwargs: "judge0-processing-token",
    )

    execute_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/execute",
        headers=headers,
    )
    assert execute_response.status_code == 200

    monkeypatch.setattr(
        "app.interview.service.get_judge0_submission",
        lambda token: {
            "stdout": None,
            "stderr": None,
            "status": {
                "id": 2,
                "description": "Processing",
            },
        },
    )

    refresh_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/refresh",
        headers=headers,
    )

    assert refresh_response.status_code == 200
    assert refresh_response.json()["execution_status"] == "RUNNING"

def test_other_user_cannot_execute_another_users_submission(client):
    owner_headers = auth_headers(
        client,
        "owner-execute@example.com",
    )
    other_headers = auth_headers(
        client,
        "other-execute@example.com",
    )

    interview_id = create_interview(client, owner_headers)

    move_to_coding_stage(
        client,
        owner_headers,
        interview_id,
    )
    turn_id = create_turn(
        client,
        owner_headers,
        interview_id,
    )

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=owner_headers,
        json={
            "language": "python",
            "source_code": "print('private code')",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/execute",
        headers=other_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Interview not found"

def test_other_user_cannot_refresh_another_users_submission(client):
    owner_headers = auth_headers(
        client,
        "owner-refresh@example.com",
    )
    other_headers = auth_headers(
        client,
        "other-refresh@example.com",
    )

    interview_id = create_interview(client, owner_headers)

    move_to_coding_stage(
        client,
        owner_headers,
        interview_id,
    )
    turn_id = create_turn(
        client,
        owner_headers,
        interview_id,
    )

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=owner_headers,
        json={
            "language": "python",
            "source_code": "print('private output')",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/refresh",
        headers=other_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Interview not found"

def test_refresh_returns_503_for_invalid_judge0_result(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_interview(client, headers)

    move_to_coding_stage(client, headers, interview_id)
    turn_id = create_turn(client, headers, interview_id)

    submission_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions",
        headers=headers,
        json={
            "language": "python",
            "source_code": "print('AURA')",
        },
    )
    assert submission_response.status_code == 200
    submission_id = submission_response.json()["id"]

    monkeypatch.setattr(
        "app.interview.service.submit_code_to_judge0",
        lambda **kwargs: "judge0-invalid-result-token",
    )

    execute_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/execute",
        headers=headers,
    )
    assert execute_response.status_code == 200

    monkeypatch.setattr(
        "app.interview.service.get_judge0_submission",
        lambda token: {
            "stdout": None,
            "stderr": None,
        },
    )

    refresh_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}/refresh",
        headers=headers,
    )

    assert refresh_response.status_code == 503
    assert refresh_response.json()["detail"] == (
        "Code execution service is unavailable"
    )

    status_response = client.get(
        f"/api/v1/interviews/{interview_id}/turns/"
        f"{turn_id}/submissions/{submission_id}",
        headers=headers,
    )

    assert status_response.status_code == 200
    assert status_response.json()["execution_status"] == "RUNNING"