from types import SimpleNamespace

import pytest
from google.genai.errors import ServerError

from app.interview.question_generator import (
    GeminiGenerationError,
    QUESTION_MAX_OUTPUT_TOKENS,
    generate_interview_question,
)


def test_question_uses_resume_context(monkeypatch):
    captured = {}

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            captured["prompt"] = contents
            captured["config"] = config
            return SimpleNamespace(text="Tell me about your AURA project?")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_client",
        lambda: FakeClient(),
    )
    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_model",
        lambda: "test-model",
    )

    question = generate_interview_question(
        role="AI Developer",
        stage="TECHNICAL",
        difficulty="INTERMEDIATE",
        previous_questions=[],
        resume_text="Built a RAG resume analyzer using FAISS.",
    )

    assert question == "Tell me about your AURA project?"
    assert "Built a RAG resume analyzer using FAISS." in captured["prompt"]
    assert captured["config"].max_output_tokens == QUESTION_MAX_OUTPUT_TOKENS
    assert captured["config"].thinking_config.thinking_level.value == "LOW"
    assert captured["config"].automatic_function_calling.disable is True

def test_long_resume_is_limited(monkeypatch):
    captured = {}

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            captured["prompt"] = contents
            return SimpleNamespace(text="Tell me about your project?")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_client",
        lambda: FakeClient(),
    )
    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_model",
        lambda: "test-model",
    )

    resume_text = "A" * 12_000 + "TAIL"

    generate_interview_question(
        role="AI Developer",
        stage="TECHNICAL",
        difficulty="INTERMEDIATE",
        previous_questions=[],
        resume_text=resume_text,
    )

    assert "A" * 12_000 in captured["prompt"]
    assert "TAIL" not in captured["prompt"]


def test_complete_question_with_period_is_normalized(monkeypatch):
    class FakeModels:
        def generate_content(self, *, model, contents, config):
            return SimpleNamespace(text="Tell me how you built the project.")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_client",
        lambda: FakeClient(),
    )
    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_model",
        lambda: "test-model",
    )

    question = generate_interview_question(
        role="AI Developer",
        stage="TECHNICAL",
        difficulty="INTERMEDIATE",
        previous_questions=[],
        resume_text="Built a project.",
    )

    assert question == "Tell me how you built the project?"


def test_incomplete_question_is_retried(monkeypatch):
    prompts = []
    responses = iter(
        [
            SimpleNamespace(text="In your AI Hiring System project, you built a"),
            SimpleNamespace(
                text=(
                    "In your AI Hiring System project, how did you design "
                    "the human-in-the-loop review process?"
                )
            ),
        ]
    )

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            prompts.append(contents)
            return next(responses)

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_client",
        lambda: FakeClient(),
    )
    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_model",
        lambda: "test-model",
    )

    question = generate_interview_question(
        role="AI Developer",
        stage="TECHNICAL",
        difficulty="INTERMEDIATE",
        previous_questions=[],
        resume_text="Built an AI Hiring System with human-in-the-loop review.",
    )

    assert question.endswith("?")
    assert "incomplete" in prompts[1].lower()
    assert (
        "Incomplete draft: In your AI Hiring System project, you built a"
        in prompts[1]
    )
    assert len(prompts) == 2


def test_max_tokens_finish_reason_is_retried_even_with_punctuation(monkeypatch):
    responses = iter(
        [
            SimpleNamespace(
                text="What did you build in the project?",
                candidates=[SimpleNamespace(finish_reason="MAX_TOKENS")],
            ),
            SimpleNamespace(
                text="How did you evaluate the RAG pipeline's accuracy?",
                candidates=[SimpleNamespace(finish_reason="STOP")],
            ),
        ]
    )

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            return next(responses)

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_client",
        lambda: FakeClient(),
    )
    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_model",
        lambda: "test-model",
    )

    question = generate_interview_question(
        role="AI Developer",
        stage="TECHNICAL",
        difficulty="INTERMEDIATE",
        previous_questions=[],
        resume_text="Built and evaluated a RAG pipeline.",
    )

    assert question == "How did you evaluate the RAG pipeline's accuracy?"


def test_server_error_retries_once_then_succeeds(monkeypatch):
    calls = 0

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise ServerError(503, {"status": "UNAVAILABLE"})
            return SimpleNamespace(text="How did you build the RAG pipeline?")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_client",
        lambda: FakeClient(),
    )
    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_model",
        lambda: "test-model",
    )
    monkeypatch.setattr("app.interview.question_generator.time.sleep", lambda _: None)

    question = generate_interview_question(
        role="AI Developer",
        stage="TECHNICAL",
        difficulty="INTERMEDIATE",
        previous_questions=[],
        resume_text="Built a RAG pipeline.",
    )

    assert question == "How did you build the RAG pipeline?"
    assert calls == 2


def test_repeated_server_error_returns_clear_generation_error(monkeypatch, caplog):
    class FakeModels:
        def generate_content(self, *, model, contents, config):
            raise ServerError(503, {"status": "UNAVAILABLE"})

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_client",
        lambda: FakeClient(),
    )
    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_model",
        lambda: "test-model",
    )
    monkeypatch.setattr("app.interview.question_generator.time.sleep", lambda _: None)

    with pytest.raises(
        GeminiGenerationError,
        match=r"temporarily unavailable \(HTTP 503\)",
    ):
        generate_interview_question(
            role="AI Developer",
            stage="TECHNICAL",
            difficulty="INTERMEDIATE",
            previous_questions=[],
            resume_text="Built a RAG pipeline.",
        )

    assert "http_status=503" in caplog.text


def test_incomplete_question_after_retry_raises_clear_error(monkeypatch, caplog):
    class FakeModels:
        def generate_content(self, *, model, contents, config):
            return SimpleNamespace(text="In your AI Hiring System project, you built a")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_client",
        lambda: FakeClient(),
    )
    monkeypatch.setattr(
        "app.interview.question_generator.get_gemini_model",
        lambda: "test-model",
    )

    with pytest.raises(
        GeminiGenerationError,
        match="could not generate a complete interview question after 2 attempts",
    ):
        generate_interview_question(
            role="AI Developer",
            stage="TECHNICAL",
            difficulty="INTERMEDIATE",
            previous_questions=[],
            resume_text="Built an AI Hiring System.",
        )

    assert "Gemini interview question incomplete:" in caplog.text
    assert "finish_reason=UNAVAILABLE" in caplog.text
