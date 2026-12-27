import re
import json
import os
from google import genai
from google.genai import types
from dotenv import load_dotenv
from generate import generate, create_offer


api = load_dotenv("API.env", override=True)


def clean_text(text: str) -> str:
    clean_input = re.sub(r'\s+', ' ', text).strip()
    return clean_input


def validate_input(name, category, city, offer):

    required_fields = {
        "name": name,
        "category": category,
        "city": city,
        "offer": offer
    }

    for f in required_fields:

        while not required_fields[f] or not required_fields[f].strip():

            required_fields[f] = input(
                f"Please enter {f}: "
            ).strip()

    return required_fields


def get_client_input():
    name = clean_text(input("what's the name of the establishment: "))
    category = clean_text(input(
        "what is the category of the shop. (restaurant, library, coffee shop...): "))
    city = clean_text(input(f"where is {name} located: "))
    offer = clean_text(input("what's the offer: "))

    shop_input = validate_input(name, category, city, offer)
    return shop_input


if __name__ == "__main__":
    shop_input = get_client_input()
    result = create_offer(shop_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
