def auth_headers(client, email: str) -> dict:
    password = "SecurePass123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Lifecycle User",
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
            "role": "Backend Developer",
            "difficulty": "INTERMEDIATE",
        },
    )
    assert response.status_code == 200

    return response.json()["id"]


def test_stage_cannot_be_skipped(client):
    headers = auth_headers(
        client,
        "skip-stage@example.com",
    )
    interview_id = create_interview(client, headers)

    response = client.patch(
        f"/api/v1/interviews/{interview_id}/stage",
        headers=headers,
        json={"next_stage": "TECHNICAL"},
    )

    assert response.status_code == 409
    assert "Expected DEVICE_CHECK" in response.json()["detail"]


def test_in_progress_interview_can_pause_and_resume(client):
    headers = auth_headers(
        client,
        "lifecycle@example.com",
    )
    interview_id = create_interview(client, headers)

    start_response = client.patch(
        f"/api/v1/interviews/{interview_id}/stage",
        headers=headers,
        json={"next_stage": "DEVICE_CHECK"},
    )
    assert start_response.status_code == 200
    assert start_response.json()["status"] == "IN_PROGRESS"

    pause_response = client.post(
        f"/api/v1/interviews/{interview_id}/pause",
        headers=headers,
    )
    assert pause_response.status_code == 200
    assert pause_response.json()["status"] == "PAUSED"

    resume_response = client.post(
        f"/api/v1/interviews/{interview_id}/resume",
        headers=headers,
    )
    assert resume_response.status_code == 200
    assert resume_response.json()["status"] == "IN_PROGRESS"


def test_user_cannot_pause_another_users_interview(client):
    owner_headers = auth_headers(
        client,
        "owner-lifecycle@example.com",
    )
    other_headers = auth_headers(
        client,
        "other-lifecycle@example.com",
    )

    interview_id = create_interview(
        client,
        owner_headers,
    )

    response = client.post(
        f"/api/v1/interviews/{interview_id}/pause",
        headers=other_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Interview not found"