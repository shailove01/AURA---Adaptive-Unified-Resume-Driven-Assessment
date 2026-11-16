from app.models.user import User


def auth_headers(client, db_session, email: str) -> dict:
    password = "SecurePass123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Adaptive Test User",
            "email": email,
            "password": password,
        },
    )
    assert register_response.status_code == 201

    user = db_session.query(User).filter(User.email == email).first()
    assert user is not None
    user.is_admin = True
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


def create_active_interview(
    client,
    headers: dict,
    role: str,
    difficulty: str,
) -> dict:
    create_response = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "role": role,
            "difficulty": difficulty,
        },
    )
    assert create_response.status_code == 200

    interview = create_response.json()

    start_response = client.patch(
        f"/api/v1/interviews/{interview['id']}/stage",
        headers=headers,
        json={"next_stage": "DEVICE_CHECK"},
    )
    assert start_response.status_code == 200

    return interview


def create_answered_and_evaluated_turn(
    client,
    headers: dict,
    interview_id: str,
    score: int,
) -> None:
    turn_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={"question_text": "Explain database indexing."},
    )
    assert turn_response.status_code == 200

    turn_id = turn_response.json()["id"]

    answer_response = client.patch(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/answer",
        headers=headers,
        json={"candidate_answer": "My interview answer."},
    )
    assert answer_response.status_code == 200

    evaluate_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/evaluate",
        headers=headers,
        json={
            "score": score,
            "feedback": "Manual evaluation for adaptive-planner test.",
        },
    )
    assert evaluate_response.status_code == 200


def test_adaptive_plan_uses_original_difficulty_without_scores(
    client,
    db_session,
):
    headers = auth_headers(
        client, db_session, "adaptive-baseline@example.com"
    )

    interview = create_active_interview(
        client,
        headers,
        role="System Developer",
        difficulty="INTERMEDIATE",
    )

    response = client.get(
        f"/api/v1/interviews/{interview['id']}/next-question-plan",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["recommended_difficulty"] == "INTERMEDIATE"


def test_high_score_increases_next_question_difficulty(client, db_session):
    headers = auth_headers(client, db_session, "adaptive-high@example.com")

    interview = create_active_interview(
        client,
        headers,
        role="System Developer",
        difficulty="INTERMEDIATE",
    )

    create_answered_and_evaluated_turn(
        client,
        headers,
        interview["id"],
        score=9,
    )

    response = client.get(
        f"/api/v1/interviews/{interview['id']}/next-question-plan",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["recommended_difficulty"] == "ADVANCED"


def test_low_score_reduces_next_question_difficulty(client, db_session):
    headers = auth_headers(client, db_session, "adaptive-low@example.com")

    interview = create_active_interview(
        client,
        headers,
        role="System Developer",
        difficulty="INTERMEDIATE",
    )

    create_answered_and_evaluated_turn(
        client,
        headers,
        interview["id"],
        score=3,
    )

    response = client.get(
        f"/api/v1/interviews/{interview['id']}/next-question-plan",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["recommended_difficulty"] == "BEGINNER"
