from app.models.user import User


def register_and_login(
    client,
    db_session,
    email: str,
    is_admin: bool = False,
) -> dict:
    password = "SecurePass123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Admin Test User",
            "email": email,
            "password": password,
        },
    )
    assert register_response.status_code == 201

    user = (
        db_session.query(User)
        .filter(User.email == email)
        .first()
    )
    assert user is not None

    user.is_admin = is_admin
    db_session.commit()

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


def test_normal_user_cannot_access_admin_dashboard(
    client,
    db_session,
):
    headers = register_and_login(
        client,
        db_session,
        "candidate@example.com",
    )

    response = client.get(
        "/api/v1/admin/dashboard",
        headers=headers,
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Administrator access required"
    )


def test_admin_can_view_global_dashboard(
    client,
    db_session,
):
    headers = register_and_login(
        client,
        db_session,
        "admin@example.com",
        is_admin=True,
    )

    response = client.get(
        "/api/v1/admin/dashboard",
        headers=headers,
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total_users"] == 1
    assert body["active_users"] == 1
    assert body["total_interviews"] == 0
    assert body["active_interviews"] == 0
    assert body["completed_interviews"] == 0
    assert body["total_answered_turns"] == 0
    assert body["average_score"] is None