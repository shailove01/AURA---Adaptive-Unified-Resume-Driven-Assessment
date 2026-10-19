import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import quote

from dotenv import load_dotenv


load_dotenv()


JUDGE0_LANGUAGE_IDS = {
    "python": 71,
    "javascript": 63,
    "java": 62,
    "cpp": 54,
}


class Judge0ConfigurationError(RuntimeError):
    pass

class Judge0RequestError(RuntimeError):
    pass

def get_judge0_base_url() -> str:
    base_url = os.getenv("JUDGE0_BASE_URL")

    if not base_url:
        raise Judge0ConfigurationError("JUDGE0_BASE_URL is not configured")

    return base_url.rstrip("/")


def get_judge0_auth_token() -> str | None:
    token = os.getenv("JUDGE0_AUTH_TOKEN")

    if not token:
        return None

    return token


def get_judge0_request_timeout_seconds() -> int:
    raw_timeout = os.getenv("JUDGE0_REQUEST_TIMEOUT_SECONDS","15")

    try:
        timeout = int(raw_timeout)
    except ValueError as exc:
        raise Judge0ConfigurationError("JUDGE0_REQUEST_TIMEOUT_SECONDS must be an integer") from exc

    if timeout <= 0:
        raise Judge0ConfigurationError("JUDGE0_REQUEST_TIMEOUT_SECONDS must be positive")

    return timeout


def submit_code_to_judge0(
    language: str,
    source_code: str) -> str:
    language_id = JUDGE0_LANGUAGE_IDS.get(language)

    if language_id is None:
        raise Judge0RequestError(f"Unsupported Judge0 language: {language}")

    payload = json.dumps(
        {
            "language_id": language_id,
            "source_code": source_code}).encode("utf-8")

    headers = {"Content-Type": "application/json"}

    auth_token = get_judge0_auth_token()

    if auth_token:
        headers["X-Auth-Token"] = auth_token

    request = Request(url=f"{get_judge0_base_url()}/submissions",
                      data=payload,
                      headers=headers,
                      method="POST")

    try:
        with urlopen(request,timeout=get_judge0_request_timeout_seconds()) as response:
            response_data = json.loads(response.read().decode("utf-8"))

    except HTTPError as exc:
        raise Judge0RequestError(f"Judge0 returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError) as exc:
        raise Judge0RequestError("Judge0 is unavailable") from exc
    except json.JSONDecodeError as exc:
        raise Judge0RequestError("Judge0 returned an invalid response") from exc

    token = response_data.get("token")

    if not isinstance(token, str) or not token:
        raise Judge0RequestError("Judge0 response did not include a submission token")

    return token

def get_judge0_submission(submission_token: str) -> dict:
    if not submission_token:
        raise Judge0RequestError("Judge0 submission token is required")

    headers = {}

    auth_token = get_judge0_auth_token()

    if auth_token:
        headers["X-Auth-Token"] = auth_token

    request = Request(
        url=(
            f"{get_judge0_base_url()}/submissions/"
            f"{quote(submission_token)}"
            "?base64_encoded=false"),

        headers=headers,
        method="GET")

    try:
        with urlopen(request,
            timeout=get_judge0_request_timeout_seconds()) as response:
            response_data = json.loads(response.read().decode("utf-8"))

    except HTTPError as exc:
        raise Judge0RequestError(f"Judge0 returned HTTP {exc.code}") from exc
    except (URLError, TimeoutError) as exc:
        raise Judge0RequestError("Judge0 is unavailable") from exc
    except json.JSONDecodeError as exc:
        raise Judge0RequestError("Judge0 returned an invalid response") from exc

    if not isinstance(response_data, dict):
        raise Judge0RequestError("Judge0 returned an invalid submission response")

    return response_data