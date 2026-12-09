from io import BytesIO

from docx import Document


def register_and_login(client):
    password = "SecurePass123!"
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Journey Candidate",
            "email": "journey-candidate@example.com",
            "password": password,
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "journey-candidate@example.com", "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_resume():
    document = Document()
    document.add_paragraph("Journey Candidate")
    document.add_paragraph("Python developer with API design experience.")
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def test_candidate_can_complete_interview_and_dashboard_updates(client, monkeypatch):
    headers = register_and_login(client)

    before = client.get("/api/v1/dashboard", headers=headers)
    assert before.status_code == 200
    assert before.json() == {
        "total_interviews": 0,
        "active_interviews": 0,
        "completed_interviews": 0,
        "total_answered_turns": 0,
        "rubric_averages": {
            "evaluated_answers": 0,
            "relevance_score": None,
            "evidence_score": None,
            "completeness_score": None,
        },
        "recent_progress": [],
    }

    resume = client.post(
        "/api/v1/resume/parse",
        headers=headers,
        files={"file": ("resume.docx", make_resume())},
    )
    assert resume.status_code == 200
    resume_text = resume.json()["extracted_text"]

    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={"role": "Product Manager", "difficulty": "INTERMEDIATE"},
    )
    assert created.status_code == 200
    interview_id = created.json()["id"]

    monkeypatch.setattr(
        "app.interview.service.generate_interview_question",
        lambda **kwargs: "How did you design an API for a project on your resume?",
    )
    monkeypatch.setattr(
        "app.interview.service.evaluate_interview_answer",
        lambda **kwargs: {
            "score": 8, "relevance_score": 8, "evidence_score": 7,
            "completeness_score": 9,
            "feedback": "Clear example with useful detail.",
        },
    )

    stage = "SETUP"
    while stage != "INTRODUCTION":
        stage = {
            "SETUP": "DEVICE_CHECK",
            "DEVICE_CHECK": "INTRODUCTION",
        }[stage]
        changed = client.patch(
            f"/api/v1/interviews/{interview_id}/stage",
            headers=headers,
            json={"next_stage": stage},
        )
        assert changed.status_code == 200

    question = client.post(
        f"/api/v1/interviews/{interview_id}/generate-question",
        headers=headers,
        json={"resume_text": resume_text},
    )
    assert question.status_code == 200
    turn_id = question.json()["id"]
    assert "project on your resume" in question.json()["question_text"]

    answer = client.patch(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/answer",
        headers=headers,
        json={"candidate_answer": "I designed a REST API with versioned routes."},
    )
    assert answer.status_code == 200

    evaluated = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/evaluate-ai",
        headers=headers,
    )
    assert evaluated.status_code == 200

    # Move through the remaining workflow stages, respecting the interview rules.
    while stage != "CLOSING":
        next_stage = {
            "INTRODUCTION": "RESUME_DISCUSSION",
            "RESUME_DISCUSSION": "TECHNICAL",
            "TECHNICAL": "CLOSING",
        }[stage]
        changed = client.patch(
            f"/api/v1/interviews/{interview_id}/stage",
            headers=headers,
            json={"next_stage": next_stage},
        )
        assert changed.status_code == 200
        stage = next_stage

    completed = client.post(
        f"/api/v1/interviews/{interview_id}/complete", headers=headers
    )
    assert completed.status_code == 200

    dashboard = client.get("/api/v1/dashboard", headers=headers)
    assert dashboard.status_code == 200
    dashboard_body = dashboard.json()
    assert dashboard_body["total_interviews"] == 1
    assert dashboard_body["active_interviews"] == 0
    assert dashboard_body["completed_interviews"] == 1
    assert dashboard_body["total_answered_turns"] == 1
    assert dashboard_body["rubric_averages"] == {
        "evaluated_answers": 1,
        "relevance_score": 8.0,
        "evidence_score": 7.0,
        "completeness_score": 9.0,
    }
    assert len(dashboard_body["recent_progress"]) == 1
    assert dashboard_body["recent_progress"][0]["role"] == "Product Manager"
    assert dashboard_body["recent_progress"][0]["overall_score"] == 8.0


def test_candidate_can_end_after_reviewing_an_evaluated_answer(
    client, monkeypatch
):
    headers = register_and_login(client)
    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={"role": "Product Manager", "difficulty": "INTERMEDIATE"},
    )
    interview_id = created.json()["id"]

    monkeypatch.setattr(
        "app.interview.service.evaluate_interview_answer",
        lambda **kwargs: {
            "score": 8, "relevance_score": 8, "evidence_score": 8,
            "completeness_score": 8, "feedback": "Clear answer.",
        },
    )

    started = client.patch(
        f"/api/v1/interviews/{interview_id}/stage",
        headers=headers,
        json={"next_stage": "DEVICE_CHECK"},
    )
    assert started.status_code == 200

    turn = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={"question_text": "How do you prioritize product work?"},
    )
    assert turn.status_code == 200
    turn_id = turn.json()["id"]

    answer = client.patch(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/answer",
        headers=headers,
        json={"candidate_answer": "I weigh user impact and effort."},
    )
    assert answer.status_code == 200

    evaluated = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/evaluate-ai",
        headers=headers,
    )
    assert evaluated.status_code == 200

    completed = client.post(
        f"/api/v1/interviews/{interview_id}/complete",
        headers=headers,
    )

    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert completed.json()["current_stage"] == "COMPLETED"


def test_candidate_can_resume_paused_interview_with_unanswered_question(
    client, monkeypatch
):
    headers = register_and_login(client)
    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={"role": "Backend Developer", "difficulty": "INTERMEDIATE"},
    )
    interview_id = created.json()["id"]

    started = client.patch(
        f"/api/v1/interviews/{interview_id}/stage",
        headers=headers,
        json={"next_stage": "DEVICE_CHECK"},
    )
    assert started.status_code == 200
    monkeypatch.setattr(
        "app.interview.service.generate_interview_question",
        lambda **kwargs: "How would you validate an API request?",
    )
    original_question = client.post(
        f"/api/v1/interviews/{interview_id}/generate-question",
        headers=headers,
    )
    assert original_question.status_code == 200

    paused = client.post(f"/api/v1/interviews/{interview_id}/pause", headers=headers)
    assert paused.status_code == 200
    resumed = client.post(f"/api/v1/interviews/{interview_id}/resume", headers=headers)
    assert resumed.status_code == 200
    assert resumed.json()["current_stage"] == "DEVICE_CHECK"

    turns = client.get(f"/api/v1/interviews/{interview_id}/turns", headers=headers)
    assert turns.status_code == 200
    assert len(turns.json()) == 1
    assert turns.json()[0]["id"] == original_question.json()["id"]
    assert turns.json()[0]["candidate_answer"] is None

    dashboard = client.get("/api/v1/dashboard", headers=headers)
    assert dashboard.status_code == 200
    assert dashboard.json()["active_interviews"] == 1


def test_resume_reports_answer_evaluation_state(client, monkeypatch):
    headers = register_and_login(client)
    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={"role": "Product Manager", "difficulty": "INTERMEDIATE"},
    )
    assert created.status_code == 200
    interview_id = created.json()["id"]

    started = client.patch(
        f"/api/v1/interviews/{interview_id}/stage",
        headers=headers,
        json={"next_stage": "DEVICE_CHECK"},
    )
    assert started.status_code == 200

    monkeypatch.setattr(
        "app.interview.service.generate_interview_question",
        lambda **kwargs: "How do you prioritize product requirements?",
    )
    question = client.post(
        f"/api/v1/interviews/{interview_id}/generate-question",
        headers=headers,
    )
    assert question.status_code == 200
    turn_id = question.json()["id"]

    answer = client.patch(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/answer",
        headers=headers,
        json={"candidate_answer": "I prioritize by impact and effort."},
    )
    assert answer.status_code == 200

    paused = client.post(
        f"/api/v1/interviews/{interview_id}/pause", headers=headers
    )
    assert paused.status_code == 200
    resumed = client.post(
        f"/api/v1/interviews/{interview_id}/resume", headers=headers
    )
    assert resumed.status_code == 200

    turns = client.get(
        f"/api/v1/interviews/{interview_id}/turns", headers=headers
    )
    assert turns.status_code == 200
    assert turns.json()[0]["candidate_answer"] == (
        "I prioritize by impact and effort."
    )
    assert turns.json()[0]["score"] is None
    assert turns.json()[0]["feedback"] is None
    assert turns.json()[0]["evaluated_at"] is None
    assert turns.json()[0]["relevance_score"] is None
    assert turns.json()[0]["evidence_score"] is None
    assert turns.json()[0]["completeness_score"] is None

    monkeypatch.setattr(
        "app.interview.service.evaluate_interview_answer",
        lambda **kwargs: {
            "score": 7, "relevance_score": 7, "evidence_score": 6,
            "completeness_score": 8, "feedback": "Clear prioritization.",
        },
    )
    evaluation = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{turn_id}/evaluate-ai",
        headers=headers,
    )
    assert evaluation.status_code == 200

    evaluated_turns = client.get(
        f"/api/v1/interviews/{interview_id}/turns", headers=headers
    )
    assert evaluated_turns.status_code == 200
    assert evaluated_turns.json()[0]["score"] == 7
    assert evaluated_turns.json()[0]["relevance_score"] == 7
    assert evaluated_turns.json()[0]["evidence_score"] == 6
    assert evaluated_turns.json()[0]["completeness_score"] == 8
    assert evaluated_turns.json()[0]["feedback"] == "Clear prioritization."
    assert evaluated_turns.json()[0]["evaluated_at"] is not None
