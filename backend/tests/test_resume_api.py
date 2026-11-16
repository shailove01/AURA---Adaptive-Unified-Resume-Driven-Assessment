from io import BytesIO

import pytest
from docx import Document

from app.resume.parser import (
    MAX_RESUME_SIZE_BYTES,
    ResumeParseError,
    extract_resume_text,
)


def register_and_login(client):
    password = "SecurePass123!"
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Resume Candidate",
            "email": "resume-candidate@example.com",
            "password": password,
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "resume-candidate@example.com",
            "password": password,
        },
    )
    assert login_response.status_code == 200

    return {
        "Authorization": (
            f"Bearer {login_response.json()['access_token']}"
        )
    }


def create_docx_resume() -> bytes:
    document = Document()
    document.add_paragraph("Aman Sharma")
    document.add_paragraph("Python developer with five years of experience.")
    file_buffer = BytesIO()
    document.save(file_buffer)
    return file_buffer.getvalue()


def test_resume_parser_rejects_files_over_size_limit():
    oversized_content = b"%PDF-" + b"x" * MAX_RESUME_SIZE_BYTES

    with pytest.raises(
        ResumeParseError,
        match="Resume must be 10 MB or smaller.",
    ):
        extract_resume_text("resume.pdf", oversized_content)


def test_resume_parse_requires_authentication(client):
    response = client.post(
        "/api/v1/resume/parse",
        files={"file": ("resume.docx", create_docx_resume())},
    )

    assert response.status_code == 401


def test_resume_parse_extracts_docx_text_without_saving_file(client):
    headers = register_and_login(client)

    response = client.post(
        "/api/v1/resume/parse",
        headers=headers,
        files={"file": ("aman-resume.docx", create_docx_resume())},
    )

    assert response.status_code == 200
    assert response.json() == {
        "file_name": "aman-resume.docx",
        "extracted_text": (
            "Aman Sharma\n"
            "Python developer with five years of experience."
        ),
    }


def test_resume_parse_rejects_unsupported_file_type(client):
    headers = register_and_login(client)

    response = client.post(
        "/api/v1/resume/parse",
        headers=headers,
        files={"file": ("resume.doc", b"legacy Word document")},
    )

    assert response.status_code == 415
    assert response.json()["detail"] == "Choose a PDF or DOCX resume."


def test_resume_parse_rejects_invalid_pdf_content(client):
    headers = register_and_login(client)

    response = client.post(
        "/api/v1/resume/parse",
        headers=headers,
        files={"file": ("resume.pdf", b"not a PDF")},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "The file content is not a valid PDF."
