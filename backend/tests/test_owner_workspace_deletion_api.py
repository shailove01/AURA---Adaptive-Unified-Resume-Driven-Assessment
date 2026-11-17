from app.core.security import hash_password
from app.models.college import College
from app.models.interview import Interview
from app.models.user import User


OWNER_PASSWORD = "OwnerPass123!"


def create_owner_and_college(client, db_session) -> tuple[dict[str, str], College]:
    owner_workspace = db_session.query(College).filter_by(
        slug="aura-workspace"
    ).one()
    owner = User(
        full_name="Platform Owner",
        email="platform-owner@example.com",
        password_hash=hash_password(OWNER_PASSWORD),
        college_id=owner_workspace.id,
        is_admin=True,
        is_platform_owner=True,
    )
    college = College(name="College to Remove", slug="remove-college")
    db_session.add_all([owner, college])
    db_session.commit()
    db_session.refresh(owner)
    db_session.refresh(college)

    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": owner.email, "password": OWNER_PASSWORD},
    )
    assert login_response.status_code == 200
    headers = {
        "Authorization": f"Bearer {login_response.json()['access_token']}"
    }
    return headers, college


def test_owner_cannot_delete_workspace_without_current_password(
    client,
    db_session,
):
    headers, college = create_owner_and_college(client, db_session)

    response = client.request(
        "DELETE",
        f"/api/v1/owner/colleges/{college.id}",
        headers=headers,
        json={"confirm_name": college.name, "current_password": "wrong"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Current password is incorrect"
    assert db_session.get(College, college.id) is not None


def test_owner_deletion_requires_exact_workspace_name(client, db_session):
    headers, college = create_owner_and_college(client, db_session)

    response = client.request(
        "DELETE",
        f"/api/v1/owner/colleges/{college.id}",
        headers=headers,
        json={
            "confirm_name": "Different college",
            "current_password": OWNER_PASSWORD,
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Workspace name confirmation does not match"
    assert db_session.get(College, college.id) is not None


def test_owner_can_delete_confirmed_workspace_and_its_accounts_and_interviews(
    client,
    db_session,
):
    headers, college = create_owner_and_college(client, db_session)
    candidate = User(
        full_name="College Candidate",
        email="college-candidate@example.com",
        password_hash=hash_password("CandidatePass123!"),
        college_id=college.id,
    )
    db_session.add(candidate)
    db_session.flush()
    interview = Interview(
        college_id=college.id,
        user_id=candidate.id,
        role="Backend Developer",
        difficulty="INTERMEDIATE",
    )
    db_session.add(interview)
    db_session.commit()
    interview_id = interview.id
    candidate_id = candidate.id

    response = client.request(
        "DELETE",
        f"/api/v1/owner/colleges/{college.id}",
        headers=headers,
        json={
            "confirm_name": college.name,
            "current_password": OWNER_PASSWORD,
        },
    )

    assert response.status_code == 204
    assert db_session.get(College, college.id) is None
    assert db_session.get(User, candidate_id) is None
    assert db_session.get(Interview, interview_id) is None
