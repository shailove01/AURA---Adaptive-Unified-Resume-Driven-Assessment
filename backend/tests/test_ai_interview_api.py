def auth_headers(
    client,
    email: str = "ai-test@example.com",
) -> dict:
    password = "SecurePass123!"

    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "AI Test User",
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


    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "AI Test User",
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


def create_active_interview(client, headers: dict) -> str:
    create_response = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "role": "System Developer",
            "difficulty": "INTERMEDIATE",
        },
    )
    assert create_response.status_code == 200

    interview_id = create_response.json()["id"]

    stage_response = client.patch(
        f"/api/v1/interviews/{interview_id}/stage",
        headers=headers,
        json={"next_stage": "DEVICE_CHECK"},
    )
    assert stage_response.status_code == 200

    return interview_id


def test_ai_question_is_created_without_real_gemini(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_active_interview(client, headers)

    def fake_generate_question(**kwargs):
        return "How would you design a REST API for user accounts?"

    monkeypatch.setattr(
        "app.interview.service.generate_interview_question",
        fake_generate_question,
    )

    response = client.post(
        f"/api/v1/interviews/{interview_id}/generate-question",
        headers=headers,
    )

    assert response.status_code == 200

    body = response.json()

    assert body["sequence_number"] == 1
    assert body["stage"] == "DEVICE_CHECK"
    assert body["question_text"] == (
        "How would you design a REST API for user accounts?"
    )
    assert body["candidate_answer"] is None


def test_new_ai_question_requires_previous_answer(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_active_interview(client, headers)

    monkeypatch.setattr(
        "app.interview.service.generate_interview_question",
        lambda **kwargs: "Explain database indexing.",
    )

    first_response = client.post(
        f"/api/v1/interviews/{interview_id}/generate-question",
        headers=headers,
    )
    assert first_response.status_code == 200

    second_response = client.post(
        f"/api/v1/interviews/{interview_id}/generate-question",
        headers=headers,
    )

    assert second_response.status_code == 409
    assert second_response.json()["detail"] == (
        "Answer the previous question before generating a new one"
    )


def test_ai_evaluation_is_saved_without_real_gemini(
    client,
    monkeypatch,
):
    headers = auth_headers(client)
    interview_id = create_active_interview(client, headers)

    turn_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={
            "question_text": "What is database normalization?"
        },
    )
    assert turn_response.status_code == 200

    turn_id = turn_response.json()["id"]

    answer_response = client.patch(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/answer",
        headers=headers,
        json={
            "candidate_answer": (
                "Normalization reduces redundant data "
                "and improves data integrity."
            )
        },
    )
    assert answer_response.status_code == 200

    monkeypatch.setattr(
        "app.interview.service.evaluate_interview_answer",
        lambda **kwargs: {
            "score": 8,
            "relevance_score": 8,
            "evidence_score": 7,
            "completeness_score": 9,
            "feedback": (
                "Clear answer; include a normal form example."
            ),
        },
    )

    evaluation_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/evaluate-ai",
        headers=headers,
    )

    assert evaluation_response.status_code == 200

    body = evaluation_response.json()

    assert body["message"] == "Answer evaluated successfully"
    assert body["score"] == 8
    assert body["relevance_score"] == 8
    assert body["evidence_score"] == 7
    assert body["completeness_score"] == 9
    assert body["feedback"] == "Clear answer; include a normal form example."
    assert body["evaluated_at"] is not None

def test_other_user_cannot_generate_ai_question(
    client,
    monkeypatch,
):
    owner_headers = auth_headers(
        client,
        email="ai-owner@example.com",
    )
    intruder_headers = auth_headers(
        client,
        email="ai-intruder@example.com",
    )

    interview_id = create_active_interview(
        client,
        owner_headers,
    )

    def gemini_must_not_be_called(**kwargs):
        raise AssertionError(
            "Gemini must not be called for an unauthorized user"
        )

    monkeypatch.setattr(
        "app.interview.service.generate_interview_question",
        gemini_must_not_be_called,
    )

    response = client.post(
        f"/api/v1/interviews/{interview_id}/generate-question",
        headers=intruder_headers,
    )

    assert response.status_code == 404

def test_blank_question_text_is_rejected(client):
    headers = auth_headers(client)
    interview_id = create_active_interview(client, headers)

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={
            "question_text": "   ",
        },
    )

    assert response.status_code == 422


def test_blank_candidate_answer_is_rejected(client):
    headers = auth_headers(client)
    interview_id = create_active_interview(client, headers)

    turn_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={
            "question_text": "Explain database indexing.",
        },
    )
    assert turn_response.status_code == 200
    turn_id = turn_response.json()["id"]

    response = client.patch(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/answer",
        headers=headers,
        json={
            "candidate_answer": "   ",
        },
    )

    assert response.status_code == 422

def test_oversized_question_and_answer_are_rejected(client):
    headers = auth_headers(client)
    interview_id = create_active_interview(client, headers)

    oversized_question_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={
            "question_text": "q" * 10_001,
        },
    )
    assert oversized_question_response.status_code == 422

    turn_response = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={
            "question_text": "Explain database indexing.",
        },
    )
    assert turn_response.status_code == 200
    turn_id = turn_response.json()["id"]

    oversized_answer_response = client.patch(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/answer",
        headers=headers,
        json={
            "candidate_answer": "a" * 20_001,
        },
    )

    assert oversized_answer_response.status_code == 422

def test_question_text_is_trimmed_before_storage(client):
    headers = auth_headers(client)
    interview_id = create_active_interview(client, headers)

    response = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={
            "question_text": "  Explain database indexing.  ",
        },
    )

    assert response.status_code == 200
    assert response.json()["question_text"] == (
        "Explain database indexing."
    )

def test_candidate_answer_is_trimmed_before_storage(client):
    headers = auth_headers(client)
    interview_id = create_active_interview(client, headers)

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
        json={"candidate_answer": "  It speeds up data lookup.  "},
    )

    assert answer_response.status_code == 200
    assert answer_response.json()["candidate_answer"] == (
        "It speeds up data lookup."
    )
