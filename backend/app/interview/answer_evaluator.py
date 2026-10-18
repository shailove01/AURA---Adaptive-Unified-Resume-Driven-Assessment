import json

from google.genai import types

from app.interview.gemini_client import (
    get_gemini_client,
    get_gemini_model,
)


class GeminiEvaluationError(RuntimeError):
    pass


def evaluate_interview_answer(
    *,
    role: str,
    stage: str,
    difficulty: str,
    question_text: str,
    candidate_answer: str,
) -> dict:
    prompt = f"""
You are AURA, a fair and constructive AI interviewer.

Evaluate the candidate's answer using the interview context below.

Role: {role}
Stage: {stage}
Difficulty: {difficulty}

Question:
{question_text}

Candidate answer:
{candidate_answer}

Return valid JSON only, with exactly these fields:
{{
  "score": 0,
  "feedback": "Brief constructive feedback"
}}

Rules:
- score must be an integer from 0 to 10.
- feedback must be concise, specific, and professional.
- Do not use markdown.
""".strip()

    try:
        client = get_gemini_client()

        response = client.models.generate_content(
            model=get_gemini_model(),
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=300,
                response_mime_type="application/json",
            ),
        )

        result = json.loads((response.text or "").strip())
    except Exception as exc:
        raise GeminiEvaluationError(
            "Gemini could not evaluate the candidate answer"
        ) from exc

    score = result.get("score")
    feedback = result.get("feedback")

    if isinstance(score, bool) or not isinstance(score, int):
        raise GeminiEvaluationError("Gemini returned an invalid score")

    if not 0 <= score <= 10:
        raise GeminiEvaluationError("Gemini returned a score outside 0 to 10")

    if not isinstance(feedback, str) or not feedback.strip():
        raise GeminiEvaluationError("Gemini returned invalid feedback")

    return {
        "score": score,
        "feedback": feedback.strip(),
    }