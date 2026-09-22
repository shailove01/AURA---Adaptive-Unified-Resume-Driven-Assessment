from google.genai import types

from app.interview.gemini_client import (
    get_gemini_client,
    get_gemini_model,
)


class GeminiGenerationError(RuntimeError):
    pass


def generate_interview_question(
    *,
    role: str,
    stage: str,
    difficulty: str,
    previous_questions: list[str],
) -> str:
    previous_questions_text = "\n".join(
        f"- {question}"
        for question in previous_questions[-5:]
    )

    if not previous_questions_text:
        previous_questions_text = "No previous questions."

    prompt = f"""
You are AURA, a professional AI interviewer.

Create exactly one interview question.

Role: {role}
Interview stage: {stage}
Difficulty: {difficulty}

Previous questions:
{previous_questions_text}

Rules:
- Ask one clear, role-relevant question.
- Do not repeat a previous question.
- Do not provide an answer, hint, scoring rubric, introduction, or markdown.
- Return only the question text.
""".strip()

    try:
        client = get_gemini_client()

        response = client.models.generate_content(
            model=get_gemini_model(),
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.4,
                max_output_tokens=250,
            ),
        )
    except Exception as exc:
        raise GeminiGenerationError(
            "Gemini could not generate an interview question"
        ) from exc

    question_text = (response.text or "").strip()

    if not question_text:
        raise GeminiGenerationError(
            "Gemini returned an empty interview question"
        )

    return question_text