def auth_headers(client, email: str) -> dict:
    password = "SecurePass123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Dashboard User",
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


def test_candidate_dashboard_requires_authentication(client):
    response = client.get("/api/v1/dashboard")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required"


def test_candidate_dashboard_only_counts_own_interviews(client):
    first_user_headers = auth_headers(
        client,
        "first-dashboard@example.com",
    )
    second_user_headers = auth_headers(
        client,
        "second-dashboard@example.com",
    )

    create_interview(client, first_user_headers)
    create_interview(client, second_user_headers)

    response = client.get(
        "/api/v1/dashboard",
        headers=first_user_headers,
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total_interviews"] == 1
    assert body["active_interviews"] == 0
    assert body["completed_interviews"] == 0
    assert body["total_answered_turns"] == 0
    assert body["average_score"] is None