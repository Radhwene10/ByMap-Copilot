import json
import re
import uuid
from datetime import date, datetime

import streamlit as st
from google.genai import errors

from generate import QUESTIONS, generate
from read_photo import read_photo

RECORDS = "records.jsonl"
DISCOUNTS = {
    None: "No discount",
    "percentage": "Percentage off",
    "amount_off": "Amount off (DT)",
    "buy_x_get_y": "Buy X get Y",
    "other": "Other",
}


# ---------- Record: one line per event, lines are only ever added ----------

def save(event, draft_id, shop_input, content):
    line = {
        "event": event,  # "generated" or "approved"
        "id": draft_id,
        "at": datetime.now().isoformat(timespec="seconds"),
        "shop_input": shop_input,
        "content": content,
    }
    with open(RECORDS, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def read_records():
    try:
        with open(RECORDS, encoding="utf-8") as f:
            return [json.loads(line) for line in f]
    except FileNotFoundError:
        return []


# ---------- Logic ----------

def make_draft(shop_input, ask):
    """Calls the model, records its answer and keeps it for the next screen."""
    try:
        with st.spinner("Writing your offer..."):
            result = generate(shop_input)
    except errors.APIError as e:
        st.error(
            f"The model did not answer ({e.code}). Wait a minute and try again.")
        return
    if result is None:
        st.error("The model gave an invalid answer twice. Please try again.")
        return

    draft_id = uuid.uuid4().hex[:8]
    save("generated", draft_id, shop_input, result)
    questions = questions_for(result) if ask else {}
    st.session_state.draft = {
        "id": draft_id, "shop_input": shop_input, "result": result, "questions": questions
    }
    st.session_state.step = "questions" if questions else "review"
    st.rerun()


def questions_for(result):
    """Same questions as create_offer(), without input()."""
    questions = {field: QUESTIONS[field] for field in result["to_complete"]}
    for item in result["ambiguous"]:
        questions[item["field"]] = item["question"]
    return questions


def numbers_in(text):
    return {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", text)}


def unknown_numbers(post, offer, shop_name):
    """Numbers written in a post that are not in the offer: an invented price or date."""
    facts = [shop_name, *offer["products"], *
             offer["conditions"], str(offer["price"] or "")]
    for day in (offer["start_date"], offer["end_date"]):
        facts.append((day or "").replace("-", " "))
    discount = offer["discount"]
    if discount:
        facts += [str(discount[k] or "") for k in ("value", "buy", "get")]
        if discount["buy"] and discount["get"]:
            # "the 3rd one is free"
            facts.append(str(discount["buy"] + discount["get"]))
    return sorted(numbers_in(post) - numbers_in(" ".join(facts)))


def problems_in(offer, posts):
    """What the owner must fix before approving."""
    problems = []
    if not offer["title"].strip() or not offer["products"]:
        problems.append("Title and products cannot be empty.")
    if offer["price"] is None and offer["discount"] is None:
        problems.append("Add a price or a discount.")
    discount = offer["discount"]
    if discount:
        if discount["type"] in ("percentage", "amount_off") and discount["value"] is None:
            problems.append("Add the value of the discount.")
        if discount["type"] == "buy_x_get_y" and not (discount["buy"] and discount["get"]):
            problems.append("Fill in both numbers of the discount.")
    if not offer["start_date"]:
        problems.append("Add the start date.")
    if not offer["end_date"]:
        problems.append("Add the end date.")
    if offer["start_date"] and offer["end_date"] and offer["end_date"] < offer["start_date"]:
        problems.append("The end date is before the start date.")
    if not all(post.strip() for post in posts.values()):
        problems.append("A post is empty.")
    return problems


# ---------- Screens ----------

def show_request():
    with st.form("request"):
        name = st.text_input("Shop name")
        left, right = st.columns(2)
        category = left.text_input(
            "Category", placeholder="restaurant, bookshop, café...")
        city = right.text_input("City")
        offer = st.text_area("Your offer, in a few words",
                             placeholder="tuna pizza buy 2 get 1 free this weekend")
        sent = st.form_submit_button("Create my offer", type="primary")

    if sent:
        shop_input = {"name": name, "category": category,
                      "city": city, "offer": offer}
        shop_input = {k: " ".join(v.split()) for k, v in shop_input.items()}
        empty = [k for k, v in shop_input.items() if not v]
        if empty:
            st.error("Please fill in: " + ", ".join(empty))
        else:
            make_draft(shop_input, ask=True)


def show_questions():
    draft = st.session_state.draft
    st.subheader("A few questions")
    st.write(f"You wrote: *{draft['shop_input']['offer']}*")
    with st.form("questions"):
        answers = {field: st.text_input(question, key=f"answer_{draft['id']}_{field}")
                   for field, question in draft["questions"].items()}
        st.caption(
            "Leave a box empty if you don't know yet. Nothing will be guessed.")
        sent = st.form_submit_button("Continue", type="primary")

    if sent:
        text = "".join(f". {field}: {a.strip()}" for field,
                       a in answers.items() if a.strip())
        if text:
            shop_input = {**draft["shop_input"],
                          "offer": draft["shop_input"]["offer"] + text}
            make_draft(shop_input, ask=False)
        else:
            st.session_state.step = "review"
            st.rerun()


def show_review():
    draft = st.session_state.draft
    result, key = draft["result"], draft["id"]
    offer, evidence = result["offer"], result["evidence"]
    discount = offer["discount"] or {
        "type": None, "value": None, "buy": None, "get": None}

    def quote(field):
        """The owner's words behind a value, or a reminder that it is missing."""
        if offer[field] is not None:
            return f"You wrote: “{evidence[field]}”"
        return ":orange[To complete]" if field in result["to_complete"] else "Not given"

    st.subheader("Check your offer")
    st.caption("Not published. Correct anything you like, then approve.")

    for phrase in result["misleading_wording"]:
        st.warning(f"This wording may mislead customers: {phrase}")
    for item in result["ambiguous"]:
        st.warning(f"Still unclear: {item['question']}")

    title = st.text_input("Title", offer["title"], key=f"title_{key}")
    products = st.text_input("Products, separated by ;", "; ".join(offer["products"]),
                             key=f"products_{key}")

    left, right = st.columns(2)
    price = left.number_input("Price (DT)", min_value=0.001, value=as_float(offer["price"]),
                              format="%0.3f", key=f"price_{key}")
    left.caption(quote("price"))
    kind = right.selectbox("Discount", list(DISCOUNTS), list(DISCOUNTS).index(discount["type"]),
                           format_func=DISCOUNTS.get, key=f"kind_{key}")
    right.caption(quote("discount"))

    value = buy = get = None
    if kind in ("percentage", "amount_off", "other"):
        value = right.number_input("Discount value", min_value=0.001,
                                   value=as_float(discount["value"]), key=f"value_{key}")
    if kind == "buy_x_get_y":
        buy = right.number_input(
            "Buy", min_value=1, value=discount["buy"], key=f"buy_{key}")
        get = right.number_input(
            "Get free", min_value=1, value=discount["get"], key=f"get_{key}")

    left, right = st.columns(2)
    start = left.date_input("Start date", as_date(offer["start_date"]), format="DD/MM/YYYY",
                            key=f"start_{key}")
    left.caption(quote("start_date"))
    end = right.date_input("End date", as_date(offer["end_date"]), format="DD/MM/YYYY",
                           key=f"end_{key}")
    right.caption(quote("end_date"))

    conditions = st.text_area("Conditions, one per line (empty = no conditions)",
                              "\n".join(offer["conditions"]), key=f"conditions_{key}")
    if "conditions" in result["to_complete"]:
        st.caption(":orange[To complete, or leave empty if there are none]")

    edited = {
        "title": title,
        "products": [p.strip() for p in products.split(";") if p.strip()],
        "discount": {"type": kind, "value": value, "buy": buy, "get": get} if kind else None,
        "price": price,
        "start_date": start.isoformat() if start else None,
        "end_date": end.isoformat() if end else None,
        "conditions": [c.strip() for c in conditions.splitlines() if c.strip()],
    }

    st.subheader("Posts")
    st.caption("If you changed a value above, change it here too.")
    posts = {}
    for lang, label in (("fr", "French"), ("ar", "Arabic"), ("derja", "Derja")):
        posts[lang] = st.text_area(
            label, result["posts"][lang], key=f"{lang}_{key}")
        for number in unknown_numbers(posts[lang], edited, draft["shop_input"]["name"]):
            st.warning(
                f"{label} post: {number:g} is not in your offer. Is it right?")

    problems = problems_in(edited, posts)
    if problems:
        st.info("Before you can approve:\n" +
                "\n".join(f"- {p}" for p in problems))
    if st.button("Approve this offer", type="primary", disabled=bool(problems)):
        save("approved", draft["id"], draft["shop_input"], {
             "offer": edited, "posts": posts})
        st.session_state.step = "done"
        st.rerun()


def show_done():
    st.success("Offer approved and saved. You can find it in the History tab.")


def show_history():
    records = read_records()
    if not records:
        st.write("Nothing yet.")
    approved = {r["id"]: r for r in records if r["event"] == "approved"}
    for r in reversed([r for r in records if r["event"] == "generated"]):
        final = approved.get(r["id"])
        status = "✅ Approved" if final else "📝 Not approved"
        with st.expander(f"{status} · {r['shop_input']['name']} · {r['content']['offer']['title']}"):
            st.write(f"Request: *{r['shop_input']['offer']}*")
            left, right = st.columns(2)
            left.write(f"**Generated** {r['at']}")
            left.json(r["content"])
            if final:
                right.write(f"**Approved** {final['at']}")
                right.json(final["content"])


def as_float(number):
    return None if number is None else float(number)


def as_date(text):
    return date.fromisoformat(text) if text else None


# ---------- Page ----------

st.set_page_config(page_title="ByMap offer copilot", page_icon="📍")
# Arabic is written right to left: each text box follows the language inside it.
st.html(
    "<style>textarea {unicode-bidi: plaintext; text-align: start;}</style>")
st.title("📍 ByMap offer copilot")

create_tab, history_tab = st.tabs(["Create an offer", "History"])
with create_tab:
    step = st.session_state.get("step", "request")
    if step != "request" and st.button("Start a new offer"):
        st.session_state.step = "request"
        st.rerun()
    {"request": show_request, "questions": show_questions,
     "review": show_review, "done": show_done}[step]()
with history_tab:
    show_history()
