import json
import logging
import time

from google.genai import types
from google.genai.errors import ServerError

from app.interview.gemini_client import (
    get_gemini_client,
    get_gemini_model,
)


class GeminiEvaluationError(RuntimeError):
    pass


MAX_SERVER_ERROR_ATTEMPTS = 2
EVALUATION_MAX_OUTPUT_TOKENS = 180


def evaluate_interview_answer(
    *,
    role: str,
    stage: str,
    difficulty: str,
    question_text: str,
    candidate_answer: str,
) -> dict:
    started_at = time.perf_counter()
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

    model = "unresolved"
    try:
        client = get_gemini_client()
        model = get_gemini_model()

        for attempt in range(MAX_SERVER_ERROR_ATTEMPTS):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.1,
                        max_output_tokens=EVALUATION_MAX_OUTPUT_TOKENS,
                        response_mime_type="application/json",
                        automatic_function_calling=(
                            types.AutomaticFunctionCallingConfig(disable=True)
                        ),
                        thinking_config=types.ThinkingConfig(
                            thinking_level="low"
                        ),
                    ),
                )
                break
            except ServerError as exc:
                logging.getLogger("uvicorn.error").warning(
                    "Gemini evaluation server error: model=%s attempt=%s/%s "
                    "http_status=%s provider_status=%s",
                    model,
                    attempt + 1,
                    MAX_SERVER_ERROR_ATTEMPTS,
                    exc.code,
                    exc.status or "UNAVAILABLE",
                )
                if attempt + 1 == MAX_SERVER_ERROR_ATTEMPTS:
                    raise GeminiEvaluationError(
                        "Gemini service is temporarily unavailable; "
                        "please try again shortly"
                    ) from exc
                time.sleep(0.5)

        try:
            result = json.loads((response.text or "").strip())
        except json.JSONDecodeError as exc:
            output_text = response.text or ""
            logging.getLogger("uvicorn.error").warning(
                "Gemini evaluation returned invalid JSON: model=%s "
                "output_characters=%s",
                model,
                len(output_text),
            )
            raise GeminiEvaluationError(
                "Gemini returned an invalid evaluation response; "
                "please try again"
            ) from exc
    except GeminiEvaluationError:
        raise
    except Exception as exc:
        logging.getLogger("uvicorn.error").error(
            "Gemini answer evaluation request failed: model=%s error_type=%s",
            model,
            type(exc).__name__,
        )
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

    evaluation_result = {
        "score": score,
        "feedback": feedback.strip(),
    }
    logging.getLogger("uvicorn.error").info(
        "Gemini answer evaluation completed: model=%s elapsed_ms=%d "
        "prompt_characters=%d",
        model,
        round((time.perf_counter() - started_at) * 1000),
        len(prompt),
    )
    return evaluation_result
