import os 
from dotenv import load_dotenv
from google import genai

load_dotenv()

class GeminiConfigurationError(RuntimeError):
    pass


def get_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise GeminiConfigurationError(
            "GEMINI_API_KEY is not configured"
        )

    return genai.Client(api_key=api_key)


def get_gemini_model() -> str:
    return os.getenv(
        "GEMINI_MODEL",
        "gemini-3.5-flash-lite",
    )
