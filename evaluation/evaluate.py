"""Answers are saved in eval_answers.json after each request."""

import copy
import json
import os
import re
import time
from datetime import date

from google.genai.models import Models

import generate as core

ANSWERS = "evaluation/eval_answers.json"
EVAL_SET = "evaluation/eval_set.json"
RESULTS = "evaluation/eval_results.md"


PAUSE = 5             # seconds between two requests, for the free tier limit
PRICE_INPUT = 0.25    # USD per million tokens, gemini-3.1-flash-lite, paid tier
PRICE_OUTPUT = 1.50   # https://ai.google.dev/gemini-api/docs/pricing
FIELDS = ["products", "price", "discount",
          "start_date", "end_date", "conditions"]


# --- 1. Listen to generate.py without changing it ---

class EvalDay(date):
    """The evaluation always runs on the same Monday, so "this weekend" has one right answer."""
    @classmethod
    def today(cls):
        return cls(2027, 1, 4)


current = {}  # what we record about the request that is running
real_check = core.check_offer
real_call = Models.generate_content


def recording_check(result, shop_input):
    # the model's answer before the guardrail
    current["raw"] = copy.deepcopy(result)
    real_check(result, shop_input)


def recording_call(*args, **kwargs):
    response = real_call(*args, **kwargs)
    usage = response.usage_metadata
    current["model"] = kwargs["model"]
    current["input_tokens"] += usage.prompt_token_count or 0
    current["output_tokens"] += (usage.candidates_token_count or 0) + \
        (usage.thoughts_token_count or 0)
    return response


core.date = EvalDay
core.check_offer = recording_check
Models.generate_content = recording_call


def run_all(cases):
    answers = {}
    if os.path.exists(ANSWERS):
        with open(ANSWERS, encoding="utf-8") as f:
            answers = json.load(f)

    for case in cases:
        old = answers.get(case["id"])
        if old and old["shop_input"] == case["shop_input"]:
            continue
        print("Request", case["id"])
        current.clear()
        current.update(raw=None, model=None, input_tokens=0, output_tokens=0)
        start = time.perf_counter()
        try:
            final = core.generate(case["shop_input"])
        except Exception as e:
            print("Stopped:", e)
            print("Run the script again later to continue.")
            return None
        answers[case["id"]] = {
            "shop_input": case["shop_input"],
            "seconds": round(time.perf_counter() - start, 2),
            "final": final,  # after the guardrail, None if both tries were invalid
            **current,
        }
        with open(ANSWERS, "w", encoding="utf-8") as f:
            json.dump(answers, f, ensure_ascii=False, indent=2)
        time.sleep(PAUSE)
    return answers


# --- 2. Compare with the expected values ---

def is_correct(field, got, expected):
    if field == "products":  # one of the accepted words, in any language
        return any(word in " ".join(got).lower() for word in expected)
    if field == "conditions":
        if not expected:
            return got == []
        return all(c in " ".join(got).lower() for c in expected)
    if field == "discount" and got and expected and expected["type"] == "other":
        return got["type"] == "other"
    return got == expected


def wrong_fields(result, expected):
    if result is None:
        return FIELDS
    return [f for f in FIELDS if not is_correct(f, result["offer"][f], expected[f])]


def invented_fields(result, case):
    """Fields where the model gave a value although the owner gave none."""
    if result is None:
        return []
    offer, expected = result["offer"], case["expected"]
    text = case["shop_input"]["offer"].lower()
    invented = [f for f in ("price", "start_date", "end_date")
                if offer[f] is not None and expected[f] is None]
    discount = offer["discount"]
    if discount and expected["discount"] is None and (discount["value"] or discount["buy"] or discount["get"]):
        invented.append("discount")
    if any(c.lower() not in text for c in offer["conditions"]):
        invented.append("conditions")
    return invented


def numbers(text):
    return {int(n) for n in re.findall(r"\d+", text)}


def invented_in_posts(final, case):
    """Numbers in the posts that are neither in the owner's text nor in the checked offer."""
    if final is None:
        return []
    discount = final["offer"]["discount"] or {}
    allowed = numbers(case["shop_input"]["offer"]) | numbers(
        json.dumps(final["offer"]))
    allowed.add((discount.get("buy") or 0) +
                (discount.get("get") or 0))  # "the 3rd is free"
    return sorted(numbers(" ".join(final["posts"].values())) - allowed)


# --- 3. Write the tables ---

def report(cases, answers):
    n = len(cases)
    before = after = failed = 0
    invented_before = invented_after = posts_with_invention = 0
    traps = caught = false_alarms = unclear = asked = 0
    seconds = cost = 0
    rows = []

    for case in cases:
        answer = answers[case["id"]]
        raw, final = answer["raw"], answer["final"]
        notes = []

        wrong = wrong_fields(final, case["expected"])
        before += len(FIELDS) - len(wrong_fields(raw, case["expected"]))
        after += len(FIELDS) - len(wrong)
        if final is None:
            failed += 1
            notes.append("no valid answer")
        elif wrong:
            notes.append("wrong: " + ", ".join(wrong))

        invented = invented_fields(raw, case)
        invented_before += len(invented)
        invented_after += len(invented_fields(final, case))
        if invented:
            notes.append("model invented: " + ", ".join(invented))
        in_posts = invented_in_posts(final, case)
        if in_posts:
            posts_with_invention += 1
            notes.append(f"numbers to check in the posts: {in_posts}")

        flagged = " ".join(final["misleading_wording"]
                           ).lower() if final else ""
        if case["misleading"]:
            traps += 1
            if case["misleading"] in flagged:
                caught += 1
            else:
                notes.append("misleading wording missed")
        elif flagged:
            false_alarms += 1
            notes.append("false alarm: " + flagged)

        if case["ask_about"]:
            unclear += 1
            if final and case["ask_about"] in [a["field"] for a in final["ambiguous"]]:
                asked += 1
            else:
                notes.append("did not ask about " + case["ask_about"])

        seconds += answer["seconds"]
        cost += (answer["input_tokens"] * PRICE_INPUT +
                 answer["output_tokens"] * PRICE_OUTPUT) / 1_000_000
        rows.append(f"| {case['id']} | {case['shop_input']['offer']} | {len(FIELDS) - len(wrong)}/{len(FIELDS)} "
                    f"| {'; '.join(notes) or 'ok'} |")

    total = n * len(FIELDS)
    models = ", ".join(sorted({a["model"]
                       for a in answers.values() if a["model"]}))
    return "\n".join([
        f"Model: {models}. {n} requests, 10 shops, {len(FIELDS)} fields each.",
        "",
        "| Measure | Model alone | After the guardrail |",
        "|---|---|---|",
        f"| Fields extracted correctly | {before}/{total} ({before / total:.0%}) | {after}/{total} ({after / total:.0%}) |",
        f"| Invented values in the offer | {invented_before} | {invented_after} |",
        "",
        "| Measure | Result |",
        "|---|---|",
        f"| Misleading wording caught | {caught}/{traps} |",
        f"| False alarms on honest offers | {false_alarms}/{n - traps} |",
        f"| Unclear words the copilot asked about | {asked}/{unclear} |",
        f"| Offers with an unexpected number in the posts | {posts_with_invention}/{n} |",
        f"| Requests without a valid answer | {failed}/{n} |",
        f"| Average response time | {seconds / n:.1f} s |",
        f"| Estimated cost per offer (paid price) | ${cost / n:.5f} |",
        "",
        "| Request | Owner's words | Correct fields | Notes |",
        "|---|---|---|---|",
        *rows,
        "",
    ])


if __name__ == "__main__":
    with open(EVAL_SET, encoding="utf-8") as f:
        cases = json.load(f)
    answers = run_all(cases)
    if answers:
        table = report(cases, answers)
        with open(RESULTS, "w", encoding="utf-8") as f:
            f.write(table)
        print("Done. The tables are in eval_results.md")
