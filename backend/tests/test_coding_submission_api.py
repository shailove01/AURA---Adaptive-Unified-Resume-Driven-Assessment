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