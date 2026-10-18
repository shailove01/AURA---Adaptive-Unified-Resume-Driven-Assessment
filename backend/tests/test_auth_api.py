def register_payload():
    return {
        "full_name": "Aman Sharma",
        "email": "aman@example.com",
        "password": "SecurePass123!",
    }


def test_register_user(client):
    response = client.post(
        "/api/v1/auth/register",
        json=register_payload(),
    )

    assert response.status_code == 201

    body = response.json()

    assert body["email"] == "aman@example.com"
    assert body["full_name"] == "Aman Sharma"
    assert body["is_admin"] is False
    assert "password" not in body
    assert "password_hash" not in body


def test_duplicate_email_is_rejected(client):
    client.post(
        "/api/v1/auth/register",
        json=register_payload(),
    )

    response = client.post(
        "/api/v1/auth/register",
        json=register_payload(),
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "An account with this email already exists"
    )


def test_login_returns_bearer_token(client):
    client.post(
        "/api/v1/auth/register",
        json=register_payload(),
    )

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "aman@example.com",
            "password": "SecurePass123!",
        },
    )

    assert response.status_code == 200

    body = response.json()

    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str)
    assert body["access_token"]


def test_me_requires_authentication(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required"