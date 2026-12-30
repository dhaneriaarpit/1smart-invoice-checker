# Smart Invoice Checker

https://arpit-invoice-checker.streamlit.app

Checks every invoice against the price both sides actually agreed to in chat.

Prices often change in a WhatsApp conversation, but the next invoice still uses the old rate. This app reads the conversation, works out which price was agreed and from which date, and shows any overcharge with the message that proves it.

![Smart Invoice Checker showing red, yellow and green bills](docs/screenshot.png)

The `demo` folder has two chats and one Excel file you can upload to try it.

## Run it

Python 3.11 or newer is needed.

```
pip install -r requirements.txt
streamlit run app.py
```

Click **Load sample data** to try it. The model trains itself on the first start.

Your data is kept only until you close or refresh the page. To save it on your own computer, and to use Ollama or retraining, run:

```
streamlit run app.py --server.address localhost -- --local
```

The **You vs AI** tab is a 5-chat game: guess if a price was agreed, then compare your score with the model and with keyword search. Chats are picked at random from the unseen test set.

## How it works

| Step | Method | File |
|---|---|---|
| Read the chat and find price, item and start date | Python rules | `src/chat.py` |
| Decide if the price was agreed, only discussed or rejected | Machine learning (TF-IDF + logistic regression) | `src/model.py` |
| Keep every agreed price with its start date | SQLite | `src/timeline.py` |
| Calculate the correct amount and the difference | Plain arithmetic | `src/checker.py` |
| Read prices written in words, such as "ninety five rupees" (optional) | Local LLM through Ollama | `src/llm.py` |

A person decides when the model is less than 75% sure, the price moves by more than 30%, the item or date is unclear, or the LLM read the price.

## Red, yellow, green

| Colour | Rule |
|---|---|
| Red | Same invoice number and item billed twice, or overcharged by 5% or more, or by ₹5,000 or more |
| Yellow | Smaller overcharge, billed less than agreed, waiting for approval, or no agreed price found |
| Green | Matches the agreed price |

These are fixed rules, not a prediction. Change the limits in `src/checker.py`.

## Results

Test wording was kept separate from training wording. 200 invoices, 47 overcharged.

| Method | Caught | False alarms |
|---|---|---|
| Keyword search | 36 of 47 | 56 |
| Latest price mentioned | 40 of 47 | 66 |
| Smart Invoice Checker, before approvals | 18 of 47, the rest held for approval | 0 |
| Smart Invoice Checker, after 27 approvals | 47 of 47 | 0 |

The model tells agreed from not agreed correctly 90% of the time (keyword search: 76%), and 98% of the time when it is sure.

Run `python -m src.evaluate` to repeat this, `python -m src.tune` to see how the 75% limit was chosen, and `python -m pytest` for the tests.

## Large files

Measured in the real app on a 2-core, 8 GB machine, from clicking **Check invoices** to seeing the result:

| Data | Time |
|---|---|
| 2 lakh invoices, CSV (13 MB) | 2.0 s |
| 2 lakh invoices, Excel (8 MB) | 2.9 s |
| 10 lakh invoices, CSV (61 MB) | 5.0 s |
| 2 lakh invoices and a chat with 1 lakh messages | 7.6 s |

Bills are checked as whole columns (`merge_asof`), the result is saved until something changes, and the table shows 100 rows per page. Uploads are limited to 200 MB per file (`.streamlit/config.toml`). The real limit is the computer's memory: the app used about 1.5 GB during these tests. One Excel sheet holds at most 10,48,576 rows, so use CSV above that.

Make a practice file with `python -m src.make_big 200000`, then upload it with the chats in `data/chats`.

## Limits

- A reply counts only if it comes within 14 days of the price message.
- All sample data is made up. Real chats will be harder, so test on real, permitted data before relying on it.
- The last row assumes a person answers all 27 questions correctly. A wrong approval gives a wrong result.
- English messages and one unit price per item. Quantity discounts are not supported yet.
- The Ollama option was tested with a stand-in server, not yet with a real model.
- The colours were checked for colour-blind readers, and every status also has its own shape and label.
- The app has no login. Online, each visitor gets a private, temporary space, but use made-up data there. For real data, run it on your own computer.

## Your own files

- **Chats:** WhatsApp export without media, one `.txt` per vendor. The file name must match the vendor name in the invoices.
- **Invoices:** `.csv` or `.xlsx` with `invoice_no, vendor, item, invoice_date, quantity, unit_price, amount`. Dates can be `20/03/2026`, `2026-03-20` or real Excel dates. `05/04/2026` is read as 5 April.
- Use company data only with permission, and never commit it to GitHub.
