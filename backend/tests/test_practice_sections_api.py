def register_and_login(client, email: str) -> dict:
    password = "SecurePass123!"
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Practice Candidate",
            "email": email,
            "password": password,
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_explicit_dsa_section_selects_coding_flow_and_is_listed(client):
    headers = register_and_login(client, "dsa-section@example.com")

    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "role": "Software Engineer",
            "difficulty": "INTERMEDIATE",
            "section_type": "DSA",
        },
    )

    assert created.status_code == 200
    assert created.json()["section_type"] == "DSA"
    assert created.json()["interview_mode"] == "CODING"
    assert created.json()["coding_required"] is True

    listed = client.get("/api/v1/interviews", headers=headers)
    assert listed.status_code == 200
    assert listed.json()[0]["section_type"] == "DSA"


def test_legacy_standard_interview_is_classified_as_technical(client):
    headers = register_and_login(client, "technical-section@example.com")

    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "role": "Product Manager",
            "difficulty": "INTERMEDIATE",
            "interview_mode": "STANDARD",
        },
    )

    assert created.status_code == 200
    assert created.json()["section_type"] == "TECHNICAL"
    assert created.json()["interview_mode"] == "STANDARD"


def test_timed_interview_gets_server_deadline_when_started(client):
    headers = register_and_login(client, "timed-section@example.com")

    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "role": "Backend Developer",
            "difficulty": "INTERMEDIATE",
            "section_type": "TECHNICAL",
            "time_limit_seconds": 900,
        },
    )

    assert created.status_code == 200
    assert created.json()["time_limit_seconds"] == 900
    assert created.json()["deadline_at"] is None

    started = client.patch(
        f"/api/v1/interviews/{created.json()['id']}/stage",
        headers=headers,
        json={"next_stage": "DEVICE_CHECK"},
    )

    assert started.status_code == 200
    assert started.json()["deadline_at"] is not None


def test_aptitude_questions_return_options_and_deterministic_feedback(client):
    headers = register_and_login(client, "aptitude-section@example.com")
    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={"role": "Graduate Trainee", "difficulty": "BEGINNER", "section_type": "APTITUDE"},
    )
    assert created.status_code == 200
    interview_id = created.json()["id"]

    started = client.patch(
        f"/api/v1/interviews/{interview_id}/stage",
        headers=headers,
        json={"next_stage": "APTITUDE"},
    )
    assert started.status_code == 200

    generated = client.post(
        f"/api/v1/interviews/{interview_id}/generate-question",
        headers=headers,
    )
    assert generated.status_code == 200
    question = generated.json()
    assert question["stage"] == "APTITUDE"
    assert len(question["answer_options"]) == 4

    submitted = client.patch(
        f"/api/v1/interviews/{interview_id}/turns/{question['id']}/answer",
        headers=headers,
        json={"candidate_answer": question["answer_options"][0]},
    )
    assert submitted.status_code == 200

    evaluated = client.post(
        f"/api/v1/interviews/{interview_id}/turns/{question['id']}/evaluate-ai",
        headers=headers,
    )
    assert evaluated.status_code == 200
    assert evaluated.json()["score"] in {0, 10}
    assert evaluated.json()["relevance_score"] is None


def test_combined_assessment_starts_with_aptitude_and_is_listed(client):
    headers = register_and_login(client, "combined-section@example.com")
    created = client.post(
        "/api/v1/interviews",
        headers=headers,
        json={"role": "Software Engineer", "difficulty": "INTERMEDIATE", "section_type": "COMBINED"},
    )
    assert created.status_code == 200
    assert created.json()["section_type"] == "COMBINED"

    started = client.patch(
        f"/api/v1/interviews/{created.json()['id']}/stage",
        headers=headers,
        json={"next_stage": "APTITUDE"},
    )
    assert started.status_code == 200
    assert started.json()["current_stage"] == "APTITUDE"

    listed = client.get("/api/v1/interviews", headers=headers)
    assert listed.status_code == 200
    assert listed.json()[0]["section_type"] == "COMBINED"


def test_admin_can_publish_and_review_company_pattern_source_changes(client, db_session, monkeypatch):
    from app.api import company_patterns
    from app.models.user import User

    password = "SecurePass123!"
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Pattern Administrator",
            "email": "pattern-admin@example.com",
            "password": password,
        },
    )
    assert registered.status_code == 201
    admin = db_session.query(User).filter(User.email == "pattern-admin@example.com").one()
    admin.is_admin = True
    db_session.commit()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "pattern-admin@example.com", "password": password},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    created = client.post(
        "/api/v1/admin/company-patterns",
        headers=headers,
        json={
            "company_name": "Example Company",
            "role_family": "Software engineering",
            "official_source_url": "https://careers.example.com/assessment",
            "sections": [
                {"section_type": "APTITUDE", "time_limit_seconds": 900, "question_count": 20},
                {"section_type": "DSA", "time_limit_seconds": 1800, "question_count": 2},
            ],
        },
    )
    assert created.status_code == 201
    assert created.json()["status"] == "DRAFT"
    pattern_id = created.json()["id"]

    published = client.post(
        f"/api/v1/admin/company-patterns/{pattern_id}/publish",
        headers=headers,
    )
    assert published.status_code == 200
    assert published.json()["version"] == 1
    assert published.json()["status"] == "PUBLISHED"

    versions = client.get(
        f"/api/v1/admin/company-patterns/{pattern_id}/versions",
        headers=headers,
    )
    assert versions.status_code == 200
    assert [version["version"] for version in versions.json()] == [1]

    public_patterns = client.get("/api/v1/company-patterns")
    assert public_patterns.status_code == 200
    assert public_patterns.json()[0]["company_name"] == "Example Company"

    monkeypatch.setattr(company_patterns, "_source_fingerprint", lambda _: "a" * 64)
    first_check = client.post(
        f"/api/v1/admin/company-patterns/{pattern_id}/check-source",
        headers=headers,
    )
    assert first_check.status_code == 200
    assert first_check.json()["source_changed"] is False

    monkeypatch.setattr(company_patterns, "_source_fingerprint", lambda _: "b" * 64)
    changed_check = client.post(
        f"/api/v1/admin/company-patterns/{pattern_id}/check-source",
        headers=headers,
    )
    assert changed_check.status_code == 200
    assert changed_check.json()["status"] == "REVIEW_REQUIRED"
    assert changed_check.json()["source_changed"] is True

    republished = client.post(
        f"/api/v1/admin/company-patterns/{pattern_id}/publish",
        headers=headers,
    )
    assert republished.status_code == 200
    assert republished.json()["version"] == 2


def test_candidate_interview_uses_published_company_pattern_snapshot(client, db_session):
    from app.models.user import User

    password = "SecurePass123!"
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Pattern Administrator",
            "email": "pattern-flow-admin@example.com",
            "password": password,
        },
    )
    assert registered.status_code == 201
    admin = db_session.query(User).filter(User.email == "pattern-flow-admin@example.com").one()
    admin.is_admin = True
    db_session.commit()
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "pattern-flow-admin@example.com", "password": password},
    )
    admin_headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    created_pattern = client.post(
        "/api/v1/admin/company-patterns",
        headers=admin_headers,
        json={
            "company_name": "Pattern Flow Company",
            "role_family": "Graduate engineer",
            "official_source_url": "https://careers.example.com/graduate",
            "sections": [
                {"section_type": "REASONING", "time_limit_seconds": 120, "question_count": 1},
                {"section_type": "HR", "time_limit_seconds": 300, "question_count": 1},
            ],
        },
    )
    assert created_pattern.status_code == 201
    pattern_id = created_pattern.json()["id"]
    published = client.post(
        f"/api/v1/admin/company-patterns/{pattern_id}/publish",
        headers=admin_headers,
    )
    assert published.status_code == 200

    candidate_headers = register_and_login(client, "pattern-flow-candidate@example.com")
    created_interview = client.post(
        "/api/v1/interviews",
        headers=candidate_headers,
        json={
            "role": "Graduate Engineer",
            "difficulty": "INTERMEDIATE",
            "company_pattern_id": pattern_id,
        },
    )
    assert created_interview.status_code == 200
    interview = created_interview.json()
    assert interview["section_type"] == "COMBINED"
    assert interview["time_limit_seconds"] == 420
    assert interview["company_pattern_version"] == 1
    assert [section["section_type"] for section in interview["company_pattern_sections"]] == ["REASONING", "HR"]

    started = client.patch(
        f"/api/v1/interviews/{interview['id']}/stage",
        headers=candidate_headers,
        json={"next_stage": "REASONING"},
    )
    assert started.status_code == 200
    reasoning_question = client.post(
        f"/api/v1/interviews/{interview['id']}/generate-question",
        headers=candidate_headers,
    )
    assert reasoning_question.status_code == 200
    assert reasoning_question.json()["stage"] == "REASONING"
    submitted = client.patch(
        f"/api/v1/interviews/{interview['id']}/turns/{reasoning_question.json()['id']}/answer",
        headers=candidate_headers,
        json={"candidate_answer": reasoning_question.json()["answer_options"][0]},
    )
    assert submitted.status_code == 200
    evaluated = client.post(
        f"/api/v1/interviews/{interview['id']}/turns/{reasoning_question.json()['id']}/evaluate-ai",
        headers=candidate_headers,
    )
    assert evaluated.status_code == 200

    advanced = client.patch(
        f"/api/v1/interviews/{interview['id']}/stage",
        headers=candidate_headers,
        json={"next_stage": "HR"},
    )
    assert advanced.status_code == 200
    assert advanced.json()["deadline_at"] != started.json()["deadline_at"]

    updated_pattern = client.patch(
        f"/api/v1/admin/company-patterns/{pattern_id}",
        headers=admin_headers,
        json={"sections": [{"section_type": "HR", "time_limit_seconds": 600, "question_count": 2}]},
    )
    assert updated_pattern.status_code == 200
    republished = client.post(
        f"/api/v1/admin/company-patterns/{pattern_id}/publish",
        headers=admin_headers,
    )
    assert republished.status_code == 200
    assert republished.json()["version"] == 2

    listed = client.get("/api/v1/interviews", headers=candidate_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["company_pattern_version"] == 1
    assert [section["section_type"] for section in listed.json()[0]["company_pattern_sections"]] == ["REASONING", "HR"]


def test_company_pattern_rejects_duplicate_or_combined_sections(client, db_session):
    from app.models.user import User

    password = "SecurePass123!"
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Pattern Administrator",
            "email": "pattern-validation-admin@example.com",
            "password": password,
        },
    )
    assert registered.status_code == 201
    admin = db_session.query(User).filter(User.email == "pattern-validation-admin@example.com").one()
    admin.is_admin = True
    db_session.commit()
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "pattern-validation-admin@example.com", "password": password},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    base_payload = {
        "company_name": "Validation Company",
        "role_family": "Graduate engineer",
        "official_source_url": "https://careers.example.com/graduate",
    }
    duplicate = client.post(
        "/api/v1/admin/company-patterns",
        headers=headers,
        json={**base_payload, "sections": [
            {"section_type": "HR", "time_limit_seconds": 120, "question_count": 1},
            {"section_type": "HR", "time_limit_seconds": 120, "question_count": 1},
        ]},
    )
    assert duplicate.status_code == 422

    combined = client.post(
        "/api/v1/admin/company-patterns",
        headers=headers,
        json={**base_payload, "sections": [
            {"section_type": "COMBINED", "time_limit_seconds": 120, "question_count": 1},
        ]},
    )
    assert combined.status_code == 422
