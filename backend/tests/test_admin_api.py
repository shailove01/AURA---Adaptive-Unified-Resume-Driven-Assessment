from app.models.user import User


def register_and_login(
    client,
    db_session,
    email: str,
    is_admin: bool = False,
    is_faculty: bool = False,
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
    user.is_faculty = is_faculty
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


def test_existing_accounts_cannot_be_promoted_to_faculty(
    client,
    db_session,
):
    admin_headers = register_and_login(
        client,
        db_session,
        "role-admin@example.com",
        is_admin=True,
    )
    candidate_headers = register_and_login(
        client,
        db_session,
        "role-candidate@example.com",
    )
    admin = db_session.query(User).filter_by(
        email="role-admin@example.com",
    ).one()
    candidate = db_session.query(User).filter_by(
        email="role-candidate@example.com",
    ).one()

    admin_response = client.patch(
        f"/api/v1/admin/users/{admin.id}/faculty",
        headers=admin_headers,
        json={"is_faculty": True},
    )
    candidate_response = client.patch(
        f"/api/v1/admin/users/{candidate.id}/faculty",
        headers=admin_headers,
        json={"is_faculty": True},
    )

    db_session.refresh(admin)
    db_session.refresh(candidate)
    assert admin_response.status_code == 404
    assert admin.is_faculty is False
    assert candidate_response.status_code == 404
    assert candidate.is_faculty is False


def test_admin_accounts_are_not_listed_or_assignable_as_faculty(
    client,
    db_session,
):
    admin_headers = register_and_login(
        client,
        db_session,
        "legacy-admin@example.com",
        is_admin=True,
    )
    candidate_headers = register_and_login(
        client,
        db_session,
        "owner@example.com",
    )
    admin = db_session.query(User).filter_by(
        email="legacy-admin@example.com",
    ).one()
    admin.is_faculty = True
    db_session.commit()
    interview_id = create_interview(client, candidate_headers)

    faculty_list_response = client.get(
        "/api/v1/admin/faculty",
        headers=admin_headers,
    )
    assignment_response = client.patch(
        f"/api/v1/admin/interviews/{interview_id}/faculty",
        headers=admin_headers,
        json={"faculty_user_id": str(admin.id)},
    )

    assert faculty_list_response.status_code == 200
    assert faculty_list_response.json() == []
    assert assignment_response.status_code == 409
    assert assignment_response.json()["detail"] == (
        "The selected user does not have faculty access"
    )


def test_faculty_only_sees_assigned_interviews_and_reports(
    client,
    db_session,
):
    admin_headers = register_and_login(
        client,
        db_session,
        "assignment-admin@example.com",
        is_admin=True,
    )
    owner_headers = register_and_login(
        client,
        db_session,
        "assignment-owner@example.com",
    )
    faculty_headers = register_and_login(
        client,
        db_session,
        "assigned-faculty@example.com",
        is_faculty=True,
    )
    other_faculty_headers = register_and_login(
        client,
        db_session,
        "other-faculty@example.com",
        is_faculty=True,
    )
    faculty = db_session.query(User).filter_by(
        email="assigned-faculty@example.com",
    ).one()
    other_faculty = db_session.query(User).filter_by(
        email="other-faculty@example.com",
    ).one()

    assigned_id = create_interview(client, owner_headers)
    other_assigned_id = create_interview(client, owner_headers)
    unassigned_id = create_interview(client, owner_headers)

    assign_response = client.patch(
        f"/api/v1/admin/interviews/{assigned_id}/faculty",
        headers=admin_headers,
        json={"faculty_user_id": str(faculty.id)},
    )
    other_assign_response = client.patch(
        f"/api/v1/admin/interviews/{other_assigned_id}/faculty",
        headers=admin_headers,
        json={"faculty_user_id": str(other_faculty.id)},
    )
    assert assign_response.status_code == 200
    assert other_assign_response.status_code == 200

    list_response = client.get(
        "/api/v1/reports/interviews",
        headers=faculty_headers,
    )
    assigned_report_response = client.get(
        f"/api/v1/reports/interviews/{assigned_id}/turns",
        headers=faculty_headers,
    )
    other_report_response = client.get(
        f"/api/v1/reports/interviews/{other_assigned_id}/turns",
        headers=faculty_headers,
    )
    unassigned_report_response = client.get(
        f"/api/v1/reports/interviews/{unassigned_id}/turns",
        headers=faculty_headers,
    )

    assert list_response.status_code == 200
    assert [item["id"] for item in list_response.json()] == [assigned_id]
    assert assigned_report_response.status_code == 200
    assert assigned_report_response.json() == []
    assert other_report_response.status_code == 404
    assert unassigned_report_response.status_code == 404


def test_report_interview_pagination_returns_distinct_pages(
    client,
    db_session,
):
    admin_headers = register_and_login(
        client,
        db_session,
        "pagination-admin@example.com",
        is_admin=True,
    )
    owner_headers = register_and_login(
        client,
        db_session,
        "pagination-owner@example.com",
    )
    created_ids = [
        create_interview(client, owner_headers)
        for _ in range(3)
    ]

    first_page = client.get(
        "/api/v1/reports/interviews?limit=2&offset=0",
        headers=admin_headers,
    )
    second_page = client.get(
        "/api/v1/reports/interviews?limit=2&offset=2",
        headers=admin_headers,
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    first_ids = [item["id"] for item in first_page.json()]
    second_ids = [item["id"] for item in second_page.json()]
    assert len(first_ids) == 2
    assert len(second_ids) == 1
    assert set(first_ids).isdisjoint(second_ids)
    assert set(first_ids + second_ids) == set(created_ids)


def test_report_pagination_rejects_invalid_limits(client, db_session):
    admin_headers = register_and_login(
        client,
        db_session,
        "pagination-validation-admin@example.com",
        is_admin=True,
    )

    oversized_page = client.get(
        "/api/v1/reports/interviews?limit=101",
        headers=admin_headers,
    )
    negative_offset = client.get(
        "/api/v1/reports/interviews?offset=-1",
        headers=admin_headers,
    )

    assert oversized_page.status_code == 422
    assert negative_offset.status_code == 422
