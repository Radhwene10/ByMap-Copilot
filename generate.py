import os
import json
from datetime import date
from pathlib import Path
from google import genai
from google.genai import types
from dotenv import load_dotenv
from jsonschema import validate, ValidationError, FormatChecker


load_dotenv("API.env", override=True)

PROMPT = Path(__file__).parent / "prompts" / "offer.txt"


QUESTIONS = {
    "products": "Which product is the offer for?",
    "price or discount": "What is the price or the discount?",
    "start_date": "When does the offer start?",
    "end_date": "When does the offer end?",
    "conditions": "Any conditions?",
}


ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def simplify(text):
    """Lowercase with Western digits, so that a quote "9" matches "٩"."""
    return text.lower().translate(ARABIC_DIGITS)


def check_offer(result, shop_input):
    """Empties every value the owner never wrote, then lists what is missing."""
    offer = result["offer"]
    text = simplify(shop_input["offer"])

    for item in result["ambiguous"]:
        if item["field"] in ("start_date", "end_date"):
            offer[item["field"]] = None
        if item["field"] == "price or discount":
            offer["price"] = offer["discount"] = None

    for field, quote in result["evidence"].items():
        if not quote or simplify(quote) not in text:
            offer[field] = None
    offer["conditions"] = [c for c in offer["conditions"] if simplify(c) in text]
    offer["products"] = [p for p in offer["products"] if simplify(p) in text]

    missing = [f for f in ("start_date", "end_date") if offer[f] is None]
    if not offer["products"]:
        missing.insert(0, "products")
    if offer["price"] is None and offer["discount"] is None:
        missing.append("price or discount")
    if not offer["conditions"] and "conditions:" not in text:
        missing.append("conditions")
    result["to_complete"] = missing


def create_offer(shop_input):
    """Generates the offer, asks the owner once, then generates it again."""
    result = generate(shop_input)
    if result is None:
        return None

    questions = {field: QUESTIONS[field] for field in result["to_complete"]}
    for item in result["ambiguous"]:
        questions[item["field"]] = item["question"]

    answers = ""
    for field, question in questions.items():
        answer = input(question + " (Enter to skip) ").strip()
        if answer:
            answers += f". {field}: {answer}"

    if answers:
        result = generate(
            {**shop_input, "offer": shop_input["offer"] + answers})
    return result


def generate(shop_input):
    client = genai.Client(
        api_key=os.environ.get("API_KEY"),
        http_options=types.HttpOptions(
            retry_options=types.HttpRetryOptions(attempts=5, initial_delay=2)
        ),
    )

    model = "gemini-3.1-flash-lite"

    prompt = PROMPT.read_text(encoding="utf-8").format(
        shop=json.dumps(shop_input, ensure_ascii=False),
        today=date.today().strftime("%A %Y-%m-%d"),
    )

    OFFER_SCHEMA = {
        "type": "object",
        "properties": {
            "offer": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "minLength": 1},
                    "products": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1}
                    },
                    "discount": {
                        "type": ["object", "null"],
                        "properties": {
                            "type": {"type": "string", "enum": ["percentage", "amount_off", "buy_x_get_y", "other"]},
                            "value": {"type": ["number", "null"], "exclusiveMinimum": 0},
                            "buy": {"type": ["integer", "null"], "minimum": 1},
                            "get": {"type": ["integer", "null"], "minimum": 1}
                        },
                        "required": ["type", "value", "buy", "get"],
                        "additionalProperties": False
                    },
                    "price": {
                        "type": ["number", "null"],
                        "exclusiveMinimum": 0
                    },
                    "start_date": {
                        "type": ["string", "null"],
                        "format": "date"
                    },
                    "end_date": {
                        "type": ["string", "null"],
                        "format": "date"
                    },
                    "conditions": {
                        "type": "array",
                        "items": {"type": "string", "minLength": 1}
                    }
                },
                "required": [
                    "title",
                    "products",
                    "discount",
                    "price",
                    "start_date",
                    "end_date",
                    "conditions"
                ],
                "additionalProperties": False
            },
            "posts": {
                "type": "object",
                "properties": {
                    "fr": {"type": "string", "minLength": 1},
                    "ar": {"type": "string", "minLength": 1},
                    "derja": {"type": "string", "minLength": 1}
                },
                "required": ["fr", "ar", "derja"],
                "additionalProperties": False
            },
            "evidence": {
                "type": "object",
                "properties": {
                    "price": {"type": ["string", "null"]},
                    "discount": {"type": ["string", "null"]},
                    "start_date": {"type": ["string", "null"]},
                    "end_date": {"type": ["string", "null"]}
                },
                "required": ["price", "discount", "start_date", "end_date"],
                "additionalProperties": False
            },
            "ambiguous": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "field": {"type": "string", "enum": list(QUESTIONS)},
                        "question": {"type": "string", "minLength": 1}
                    },
                    "required": ["field", "question"],
                    "additionalProperties": False
                }
            },
            "misleading_wording": {"type": "array", "items": {"type": "string"}}
        },
        "required": ["offer", "posts", "evidence", "misleading_wording", "ambiguous"],
        "additionalProperties": False
    }

    # Two tries: if the first answer is invalid, the model gets the error and corrects it.
    for attempt in range(2):
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=OFFER_SCHEMA
            )
        )
        try:
            result = json.loads(response.text or "")
            validate(instance=result, schema=OFFER_SCHEMA,
                     format_checker=FormatChecker())
            print("Valid output!")
            check_offer(result, shop_input)
            return result
        except json.JSONDecodeError as e:
            error = f"not valid JSON: {e}"
        except ValidationError as e:
            error = f"{e.json_path} {e.message}"
        print("Invalid output:", error)
        prompt += f"\nYour last answer was invalid: {error}. Return the corrected JSON."

    return None
