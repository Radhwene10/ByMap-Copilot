# ByMap offer copilot

A shop owner types a few words, or uploads a photo of a poster. The copilot turns them into a structured offer and three posts (French, Arabic and Tunisian Derja). It asks about anything missing or unclear, and nothing counts as approved until the owner has checked it.

This is my submission for the ByMap 2027 internship selection test, IA-02 (*Copilote Pro*). It covers the core and one extension, photo to offer.

**Results in short** (final run)

| | 20 text requests | 8 photos |
|---|---|---|
| Fields extracted correctly | 119/120 (99%) | 46/48 (96%) |
| Invented values left in the offer fields | 1 | 0 |
| Misleading wording caught | 7/7 | 2/3 |
| Average time (median) | 3.6 s (1.8 s) | 12.8 s (4.1 s) |
| Estimated cost each | $0.0007 | $0.0010 |

The prompt was improved using these same examples, so expect lower scores on new offers. The scores cover the offer fields, not the posts, which do contain mistakes. See [Evaluation](#evaluation) and [Limits](#limits).

## Screenshots

| 1. Photo to text (optional) | 2. Questions | 3. Review and approval |
|---|---|---|
| ![The text read from a poster, ready to correct](docs/1-photo.png) | ![Questions about the missing fields](docs/2-questions.png) | ![The offer to review, with a warning and fields to complete](docs/3-review.png) |

The owner skipped the questions here, so both dates are marked "To complete" and the approve button is disabled. The screens replay the model's recorded answer for this poster from photo run 2.

## How to run it

You need Python 3 (I used 3.13) and a [Gemini API key](https://aistudio.google.com/apikey). Run every command from the main folder.

**1. Install**

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

On macOS or Linux, activate with `source .venv/bin/activate`.

**2. Add your key.** Copy `API.env.example` to `API.env` and put your key in it:

```
API_KEY=your_key_here
```

`API.env` is in `.gitignore`, so the key stays out of the repository.

**3. Start the website**

```
python -m streamlit run app.py
```

There is also a terminal version, without photos or approval: `python main.py`.

**4. Run the evaluations** (optional, they call the real model)

```
python -m evaluation.evaluate
python -m evaluation.evaluate_photos
```

Answers are saved after each request, so a run stopped by a quota or a 503 error continues where it stopped. To start again from zero, first move `eval_answers.json` or `photo_answers.json` out of `evaluation/`.

## Architecture

```mermaid
flowchart TD
    P[Photo] --> R["read_photo()<br>copies the text"]
    R --> C[Owner corrects the text]
    T[A few words] --> G
    C --> G["generate()<br>model call + JSON schema"]
    G --> K["check_offer()<br>removes values without a quote"]
    K --> Q{Missing or unclear?}
    Q -- "yes, asked once" --> A[Owner answers or skips]
    A -- answers --> G
    Q -- no --> V[Review screen<br>edit and approve]
    A -- skips all --> V
    G -. generated .-> L[(records.jsonl)]
    V -. approved .-> L
```

| File | Role |
|---|---|
| `prompts/` | The two prompts: `offer.txt` and `read_photo.txt`, versioned with Git |
| `generate.py` | JSON schema, model call and guardrail (`check_offer()`) |
| `read_photo.py` | Copies the text of a photo, without interpreting it |
| `app.py` | Website: request, questions, review, approval, history |
| `main.py` | Terminal version |
| `evaluation/` | Test requests, photos, expected values, scripts and results |

### Guardrails

A JSON schema checks the shape of an answer, not its truth: `"price": 15` is valid even if the owner never said 15. So there are several layers:

1. **Schema.** It is sent to the model and checked again in the code. If the answer is invalid, the model gets the error and one more try.
2. **Quotes.** For each price, discount and date, the model must copy the owner's exact words. If the quote is not in the owner's text, the code empties the field. Capital letters and the type of digits (٩ or 9) do not matter. Products and conditions must also appear word for word.
3. **Questions.** Missing fields go into `to_complete`. For unclear words such as "ends soon", the model writes a question. Questions are asked once, so an offer needs at most two generations (each may include the one retry).
4. **Misleading wording.** The model lists phrases such as "free" when a purchase is required, or "the cheapest in Tunisia". The owner sees them as warnings.
5. **Approval.** The review screen shows the owner's words under the price, discount and dates. It warns when a number in a post is not in the offer. Approval is blocked without a product, a price or discount, and both dates.

Each generated offer and each approved version is added to `records.jsonl`, and the History tab shows them side by side. The app does not publish anything.

### Design choices

- **Code decides what is kept, not a second model.** A second model would add cost and could also be wrong. Checking a quote is free and gives the same result every time.
- **Photo to text, then text to offer.** Going straight from photo to JSON would leave no text to check the quotes against. The owner can also correct a reading mistake before it reaches the offer.
- **Streamlit.** The whole website is one Python file.

## Choice of model

I use `gemini-3.1-flash-lite` for everything. It has a [free tier](https://ai.google.dev/gemini-api/docs/pricing), reads images and accepts a JSON schema. I started with `gemma-4-31b-it`, but it kept returning 503 errors (overloaded).

## Evaluation

The evaluation always runs as if today were Monday 4 January 2027, so "this weekend" has one right answer. Six fields are scored: products, price, discount, start date, end date and conditions. "Invented" means a value the owner did not give.

### Text: 20 requests from 10 fictitious shops

The requests are in English, French, Arabic and Derja, in [`eval_set.json`](evaluation/eval_set.json).

| Measure | Run 1 | Run 2 | Run 3 (final) |
|---|---|---|---|
| Correct fields, model alone | 104/120 (87%) | 106/120 (88%) | 109/120 (91%) |
| **Correct fields, after the guardrail** | **110/120 (92%)** | **115/120 (96%)** | **119/120 (99%)** |
| Invented values, model alone | 1 | 1 | 1 |
| **Invented values, after the guardrail** | **0** | **0** | **1** |
| Misleading wording caught | 7/7 | 7/7 | 7/7 |
| False alarms on honest offers | 0/13 | 0/13 | 0/13 |
| Unclear words the copilot asked about | 5/5 | 5/5 | 4/5 |
| Average response time | 3.7 s | 2.3 s | 3.6 s |
| Estimated cost per offer | $0.00067 | $0.00068 | $0.00071 |

Details: [run 1](evaluation/results/text_run1.md), [run 2](evaluation/results/text_run2.md) ([answers](evaluation/results/text_run2_answers.json)), [run 3](evaluation/results/text_run3.md) ([answers](evaluation/results/text_run3_answers.json)).

**What changed before run 3.** I added rules written from the mistakes in run 2. For example, "this weekend" is not ambiguous, and "buy" and "get" count items, not money. All 5 wrong fields from run 2 are now correct.

**The one wrong field in run 3 is an invented date.** In 6b, the owner wrote "jusqu'au 02/03", which can mean 2 March or 3 February. In runs 1 and 2, the invented date was removed. In run 3, the model chose 2 March without asking. The guardrail kept the date, because "02/03" really is in the owner's text. Only the owner can catch this, on the review screen.

**What the guardrail changed in run 3.** It corrected 10 fields, all of them empty discounts that the model had added. It blocked no invented value in this run.

### Photos: 8 posters

The photos go through reading and generation with no correction by the owner. One is blurred on purpose, and one names no product. I added rules to the prompt before run 2 and again before run 3.

| Measure | Run 1 | Run 2 | Run 3 (final) |
|---|---|---|---|
| Words read correctly | 105/106 | 105/106 | 104/106 |
| Correct fields | 46/48 (96%) | 46/48 (96%) | 46/48 (96%) |
| Invented values in the offer | 0 | 0 | 0 |
| Misleading wording caught | 3/3 | 3/3 | 2/3 |
| False alarms on honest photos | 0/5 | 0/5 | 1/5 |
| Average time (median) | 28.6 s (14.1 s) | 6.4 s (3.7 s) | 12.8 s (4.1 s) |
| Estimated cost per photo | $0.00102 | $0.00103 | $0.00104 |

Details: [run 1](evaluation/results/photos_run1.md) ([answers](evaluation/results/photos_run1_answers.json)), [run 2](evaluation/results/photos_run2.md) ([answers](evaluation/results/photos_run2_answers.json)), [run 3](evaluation/results/photos_run3.md) ([answers](evaluation/results/photos_run3_answers.json)).

**The new rules did not raise the photo score.** They fixed some mistakes, and others appeared:

- **Pizza Napoli is now fully correct.** In run 2, the model quoted "4 janvier" from "Du 4 au 10 janvier 2027". That is not an exact copy, so the guardrail emptied a correct date. A new rule asks for the whole phrase.
- **Both wrong fields in run 3 are on the couscous poster.** The text was read with the Arabic digit ٩, but the model quoted "9 د". The guardrail treated them as different, so it emptied a correct price. "عرض خاص" ("special offer") also became an empty discount.
- **Misleading wording got worse.** "بلاش" ("free") on the tacos poster was missed, and "OFFRE SPÉCIALE" on the pizza poster was flagged for no good reason.
- **Two words count as misread in run 3.** One is ٩ for 9, which is the same number. The other is a real mistake: the Derja "زوز" ("two") was read as "زوج".

**Fixed after run 3.** `check_offer()` now treats ٩ and 9 as the same digit. I replayed the saved run 3 answers through the new code, without calling the model again. The couscous price is kept, which would give 47/48 for the photos. The text score does not change. The tables show the scores measured before this fix.

### Monthly cost for one shop

For a shop that publishes 20 offers a month, at Google's paid prices:

- Typed offers: about $0.014, or $0.028 if every offer is generated again after the owner's answers.
- Offers from a photo: about $0.021, or $0.035 with a second generation.

These figures use the average cost measured in the final evaluation run and cover only the model, not hosting.

### How far to trust these numbers

- 20 requests and 8 photos are small sets.
- The new rules were written from mistakes on these same requests and photos, so they need new examples for a fair test.
- Results change from one run to the next. In 6b, the model asked about the date in two runs and not in the third.
- Averages are pulled up by a few slow calls. In run 3, one request took 39 s, and two photos took 29 s and 51 s. The time includes automatic retries when the API is busy, which may be the cause, but I did not log them.
- The posts are not scored. The script only looks for numbers that the owner never gave, and found none in the 20 text requests.
- Costs use the [paid price](https://ai.google.dev/gemini-api/docs/pricing) of $0.25 per million input tokens and $1.50 per million output tokens. An offer regenerated after questions costs about twice as much.

## Limits

- **The posts are the weakest part.** The recorded answers contain these mistakes, which the scores above miss:
  - *Misleading claims can still be repeated.* In run 2, all three posts for 3b said "the cheapest jeans in Tunisia". A new rule fixed the French and Arabic posts in run 3, but not the Derja one.
  - *Derja can change the meaning.* In photo runs 1 and 3, "buy 2 get 1 free" became "buy 2 get 3 free". In 6b, "new customers" became "الزواولة الجدد" ("the new poor people") in run 2 and "الزلايط الجدد" in run 3.
  - *A removed value can stay in the posts.* In run 2, the unclear end date in 6b was removed from the offer, but the posts still said "until 2 March".
- **A real quote can still be misread.** The code proves that the words exist, not that the model understood them, as 6b shows. That is why the review screen shows the owner's words.
- **Exact quotes are strict.** A correct value is lost if the model rewords the quote.
- **Misleading wording depends on the model.** No code rule backs it up.
- **Editing a field does not rewrite the posts.** The owner has to change both.
- **The photos are easy.** All 8 are clean digital designs made with AI tools, and only one is blurred. There are no handwritten signs, real phone photos or full menus.
- **There are no automated tests** besides the evaluation scripts.
- **There are no user accounts,** and records are kept in one local file.

**With more time,** I would rebuild the posts from the approved offer, test on new requests and handwritten photos, and have Derja speakers rate the posts.

## Assumptions

- `price` is the amount the owner wrote for the offer as described. It is never divided into a unit price.
- "This weekend" means Saturday and Sunday.
- An offer needs both a start and an end date before approval. Conditions can stay empty.
- "Free" with a required purchase is always flagged, even when the purchase is stated.

## Data and image credits

All shops, requests and offers are fictitious, and no personal data is used. I made the 8 posters with AI tools:

| Made with | Posters |
|---|---|
| Canva AI | Café Yasmine, Librairie Ibn Khaldoun, Pizza Napoli, مطعم الواحة, Special Offer |
| Claude | French Tacos, Boutique Lina, Burger (the blurred one) |

The coffee, notebooks, pizza and couscous pictures are part of the Canva AI designs. They are not photos of real shops or products. Canva's [AI Product Terms](https://www.canva.com/policies/ai-product-terms/) apply, and its [Content License Agreement](https://www.canva.com/policies/content-license-agreement/) covers any element from its library.

## Use of AI

I used Claude (Anthropic) as an assistant throughout this project, and Canva AI for five of the test posters.

- **My part:** the first version of the code (input, JSON schema, clarifying questions), running it on the real model, finding problems such as an invented start date, and making the test posters with AI tools. I decided that the copilot should ask instead of guessing, including for a missing product, and that the owner should correct a photo's text before it is used.
- **Claude's part:** debugging and improving `generate.py`, including the prompt and the quote check, a first version of `read_photo()`, the website, the evaluation scripts, the 20 requests and the expected values, three of the posters, most of the poster texts, the analysis of the results, and the draft of this README.
- **Canva AI's part:** the other five posters.
- **In the app:** Gemini writes the offers and posts, and reads the photos.
