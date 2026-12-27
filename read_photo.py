import os
from pathlib import Path
from google import genai
from google.genai import types

PROMPT = Path(__file__).parent / "prompts" / "read_photo.txt"


def read_photo(image_bytes, mime_type):
    """Copies the text visible in a photo. It does not interpret it."""
    client = genai.Client(
        api_key=os.environ.get("API_KEY"),
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=5, initial_delay=2)
        ),
    )
    response = client.models.generate_content(
        model="gemini-3.1-flash-lite",
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            PROMPT.read_text(encoding="utf-8"),
        ],
    )
    return " ".join((response.text or "").split())


def confirm_text(text):
    """Lets the owner correct what the model read. Terminal only."""
    print("I read:", text)
    correction = input(
        "Press Enter if it is correct, or type the correct text: ").strip()
    return correction or text
