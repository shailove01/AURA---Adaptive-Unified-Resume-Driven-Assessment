def register_and_login(client, email: str) -> dict:
    password = "SecurePass123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Test User",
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

    token = login_response.json()["access_token"]

    return {
        "Authorization": f"Bearer {token}",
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


def test_interview_creation_requires_authentication(client):
    response = client.post(
        "/api/v1/interviews",
        json={
            "role": "Backend Developer",
            "difficulty": "INTERMEDIATE",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required"


def test_candidate_cannot_access_interview_summary(client):
    owner_headers = register_and_login(
        client,
        "owner@example.com",
    )
    other_headers = register_and_login(
        client,
        "other@example.com",
    )

    interview_id = create_interview(
        client,
        owner_headers,
    )

    response = client.get(
        f"/api/v1/interviews/{interview_id}/summary",
        headers=other_headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Faculty or administrator access required"
    )


def test_user_only_sees_own_interviews(client):
    first_user_headers = register_and_login(
        client,
        "first@example.com",
    )
    second_user_headers = register_and_login(
        client,
        "second@example.com",
    )

    first_interview_id = create_interview(
        client,
        first_user_headers,
    )
    create_interview(
        client,
        second_user_headers,
    )

    response = client.get(
        "/api/v1/interviews",
        headers=first_user_headers,
    )

    assert response.status_code == 200

    interviews = response.json()

    assert len(interviews) == 1
    assert interviews[0]["id"] == first_interview_id
