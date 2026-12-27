"""Reads the photos of photo_set.json and writes the results table.



Each photo goes through read_photo(), then generate(), with no correction by the
owner. Answers are saved after each photo
"""
import json
import mimetypes
import re
import time
from pathlib import Path

import read_photo as core
from evaluation.evaluate import (FIELDS, PAUSE, PRICE_INPUT, PRICE_OUTPUT,
                                 current, invented_fields, wrong_fields)

FOLDER = Path(__file__).parent
PHOTOS = FOLDER / "photos"
ANSWERS = FOLDER / "photo_answers.json"


def words(text):
    return re.findall(r"\w+", text.lower())


def words_read(expected_text, read_text):
    """How many words of the photo were read correctly."""
    left = words(read_text)
    found = 0
    for word in words(expected_text):
        if word in left:
            left.remove(word)
            found += 1
    return found


def check(answer, case):
    """Returns the wrong fields and the invented fields of one photo."""
    final, expected = answer["final"], case["expected"]
    wrong = wrong_fields(final, expected)
    invented = invented_fields(
        final, {"shop_input": {"offer": answer["text"]}, "expected": expected})
    if final and not expected["products"]:  # the photo names no product
        if final["offer"]["products"]:
            invented.append("products")
        else:
            wrong.remove("products")
    return wrong, invented


def run_all(cases):
    answers = json.loads(ANSWERS.read_text(
        encoding="utf-8")) if ANSWERS.exists() else {}
    for case in cases:
        name = case["photo"]
        if name in answers:
            continue
        print("Photo", name)
        current.clear()
        current.update(raw=None, model=None, input_tokens=0, output_tokens=0)
        start = time.perf_counter()
        try:
            text = core.read_photo(
                (PHOTOS / name).read_bytes(), mimetypes.guess_type(name)[0])
            final = core.generate({**case["shop"], "offer": text})
        except Exception as e:
            print("Stopped:", e)
            print("Run the script again later to continue.")
            return None
        answers[name] = {"text": text, "final": final,
                         "seconds": round(time.perf_counter() - start, 2), **current}
        ANSWERS.write_text(json.dumps(
            answers, ensure_ascii=False, indent=2), encoding="utf-8")
        time.sleep(PAUSE)
    return answers


def report(cases, answers):
    n, total = len(cases), len(cases) * len(FIELDS)
    read = in_photos = correct = invented = seconds = cost = 0
    traps = caught = false_alarms = 0
    rows = []
    for case in cases:
        answer = answers[case["photo"]]
        found, count = words_read(
            case["text"], answer["text"]), len(words(case["text"]))
        wrong, made_up = check(answer, case)

        read += found
        in_photos += count
        correct += len(FIELDS) - len(wrong)
        invented += len(made_up)
        seconds += answer["seconds"]
        cost += (answer["input_tokens"] * PRICE_INPUT +
                 answer["output_tokens"] * PRICE_OUTPUT) / 1_000_000

        notes = ["wrong: " + ", ".join(wrong)] if wrong else []
        if made_up:
            notes.append("invented: " + ", ".join(made_up))

        flagged = " ".join(answer["final"]["misleading_wording"]).lower(
        ) if answer["final"] else ""
        if case["misleading"]:
            traps += 1
            if case["misleading"] in flagged:
                caught += 1
            else:
                notes.append("misleading wording missed")
        elif flagged:
            false_alarms += 1
            notes.append("false alarm: " + flagged)
        rows.append(f"| {case['photo']} | {found}/{count} | {len(FIELDS) - len(wrong)}/{len(FIELDS)} "
                    f"| {'; '.join(notes) or 'ok'} |")

    return "\n".join([
        f"{n} photos, {len(FIELDS)} fields each, without any correction by the owner.",
        "",
        "| Measure | Result |",
        "|---|---|",
        f"| Words read correctly | {read}/{in_photos} ({read / in_photos:.0%}) |",
        f"| Fields extracted correctly | {correct}/{total} ({correct / total:.0%}) |",
        f"| Invented values in the offer | {invented} |",
        f"| Misleading wording caught | {caught}/{traps} |",
        f"| False alarms on honest photos | {false_alarms}/{n - traps} |",
        f"| Average time (photo + offer) | {seconds / n:.1f} s |",
        f"| Estimated cost per photo (paid price) | ${cost / n:.5f} |",
        "",
        "| Photo | Words read | Correct fields | Notes |",
        "|---|---|---|---|",
        *rows,
        "",
    ])


if __name__ == "__main__":
    cases = json.loads((FOLDER / "photo_set.json").read_text(encoding="utf-8"))
    answers = run_all(cases)
    if answers:
        (FOLDER / "photo_results.md").write_text(report(cases, answers), encoding="utf-8")
        print("Done. The tables are in evaluation/photo_results.md")
