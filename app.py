import json, re, sys
from datetime import date
from pathlib import Path
import pandas as pd
import streamlit as st
from src import llm
from src.chat import parse_chat
from src.checker import check, clean_invoices, draft_message, riskiest_first, to_csv, to_excel, EXCEL_LIMIT
from src.generate_data import DATA
from src.model import load, predict_many, train
from src import game, ui
from src.timeline import Store, read_deals_fast

st.set_page_config(page_title="Smart Invoice Checker", layout="wide")
model = st.cache_resource(load)()
# Online, every visitor gets a private, temporary space. Nothing is written to disk or shared.
# On your own computer, "streamlit run app.py -- --local" also saves your work and allows Ollama and retraining.
LOCAL = "--local" in sys.argv
SAVED = DATA / "current_invoices.parquet"
mine = st.session_state
if "store" not in mine:
    mine.store = Store(str(DATA / "app.db")) if LOCAL else Store()
    mine.bills = pd.read_parquet(SAVED) if LOCAL and SAVED.exists() else None
    mine.sample = False
store = mine.store

def checked():
    """Runs only when the bills or a deal change. Every other click reuses the saved result."""
    if mine.bills is None: return None, None
    if mine.get("done_for") != store.version:
        with st.spinner("Checking the bills..."):
            r = riskiest_first(check(mine.bills, store))
            mine.result = (r, r[r.result == "Overcharged"].sort_values("difference", ascending=False))
            mine.done_for = store.version
    return mine.result

def set_bills(bills):
    mine.bills = bills
    mine.pop("done_for", None)
    if LOCAL:
        if bills is None: SAVED.unlink(missing_ok=True)
        else: bills.to_parquet(SAVED, index=False)

def load_sample():
    store.clear()
    process([(p.stem, p.read_text(encoding="utf-8")) for p in sorted((DATA / "chats").glob("*.txt"))], pd.read_csv(DATA / "invoices.csv"))
    mine.sample = True

def process(chats, invoices, use_llm=False):
    invoices = clean_invoices(invoices)
    if mine.sample: store.clear(); mine.sample = False   # do not mix sample deals with your own
    names = {v.lower(): v for v in invoices.vendor}
    skipped = []
    for name, text in chats:
        vendor = names.get(name.strip().lower())
        messages = parse_chat(text)
        if not vendor or not messages:
            skipped.append(f"{name}: " + ("no messages could be read" if vendor else "no invoice has this vendor name"))
            continue
        items = sorted(invoices[invoices.vendor == vendor]["item"].unique())
        store.add(read_deals_fast(vendor, messages, items, lambda pairs: predict_many(model, pairs, items),
                             read_words=(lambda t: llm.read_price(t) if llm.looks_like_price(t) else None) if use_llm else None))
    set_bills(invoices)
    return skipped

st.html(ui.CSS)
st.html(ui.HERO)
if not LOCAL and "visited" not in mine:   # a new visitor sees a working demo straight away
    mine.visited = True
    load_sample()
res, over = checked()
summary = st.container()   # always present, so the tabs keep their place when the cards appear
if res is not None:
    summary.html(ui.cards(len(res), len(over), res.claim.sum(), int((res.result == "Needs approval first").sum())))
EMPTY = "Nothing here yet. Go to Upload and add your files, or load the sample data."
play, upload, approve, results, timeline, accuracy = st.tabs(["You vs AI", "Upload", "Approve deals", "Red, yellow, green", "Deal Timeline", "Model accuracy"])

with play:
    game.play(model)

with upload:
    left, right = st.columns([3, 2], gap="large")
    with left, st.container(border=True):
        st.subheader("Check your own bills")
        chats = st.file_uploader("WhatsApp chats (.txt, one per vendor, file name = vendor name)", type=["txt"], accept_multiple_files=True)
        inv = st.file_uploader("Invoices (.csv or .xlsx)", type=["csv", "xlsx"])
        use_llm = LOCAL and st.checkbox("Use local Ollama for prices written in words")
        if not LOCAL: st.caption("This is a public demo, so please use made-up data only. Your files stay in your own visit and are removed when it ends.")
        if st.button("Check invoices", type="primary", disabled=not (chats and inv)):
            try:
                df = pd.read_csv(inv, low_memory=False) if inv.name.lower().endswith(".csv") else pd.read_excel(inv, engine="calamine")
                named = [(re.sub(r"^WhatsApp Chat with |\.txt$", "", c.name), c.getvalue().decode("utf-8", "replace")) for c in chats]
                st.session_state.skipped = process(named, df, use_llm)
                st.session_state.note = "Your bills are checked. Open Approve deals next."
                st.rerun()
            except Exception as e:
                st.error(f"Could not read the invoice file. {e}")
    with right, st.container(border=True):
        st.subheader("Or try the sample")
        st.write("10 made-up vendors and 200 invoices. 47 of them charge too much.")
        if st.button("Load sample data", type="primary", width="stretch"):
            load_sample()
            st.session_state.note = "Sample data loaded. Open Approve deals next."; st.rerun()
        if res is not None and st.button("Delete all data in the app", width="stretch"):
            store.clear(); set_bills(None); st.rerun()
    if note := st.session_state.pop("note", None): st.success(note)
    for x in st.session_state.pop("skipped", []): st.warning("Skipped " + x)

with approve:
    waiting = store.rows("review")
    st.subheader(f"{len(waiting)} deals need your decision" if waiting else ("All deals are decided" if res is not None else "No deals yet"))
    st.write("The model was not sure about these. Read the chat and decide." if waiting else ("Open Red, yellow, green to see the result." if res is not None else EMPTY))
    for d in waiting[:10]:
        with st.container(border=True):
            a, b = st.columns([3, 2], gap="large")
            a.html(ui.deal_card(d))
            with b:
                item = st.text_input("Item", d["item"], key="i" + d["id"])
                c1, c2 = st.columns(2)
                price = c1.number_input("Price (₹)", min_value=0.01, value=float(d["price"]), key="p" + d["id"])
                start = c2.date_input("Starts on", date.fromisoformat(d["start"]), key="s" + d["id"], format="DD/MM/YYYY")
                if c1.button("Agreed", key="y" + d["id"], type="primary", disabled=not item.strip(), width="stretch"):
                    store.decide(d["id"], True, item.strip(), price, start); st.rerun()
                if c2.button("Not agreed", key="n" + d["id"], width="stretch"):
                    store.decide(d["id"], False, item, price, start); st.rerun()
    if len(waiting) > 10: st.caption(f"Showing 10 of {len(waiting)}. More appear as you decide.")
    done = [d for d in store.rows() if d["decided_by"] == "person"]
    if LOCAL and done and st.button(f"Retrain the model with your {len(done)} decisions"):
        train(pd.DataFrame([{"price_message": d["price_message"], "reply": d["reply"],
                             "label": "agreed" if d["status"] == "agreed" else "discussed"} for d in done]))
        st.cache_resource.clear(); st.rerun()

with results:
    if res is None: st.info(EMPTY)
    else:
        st.html(ui.lights(res))
        st.html(ui.wall(res))
        if len(res) > ui.WALL: st.caption(f"Each box is about {max(1, round(len(res) / 200)):,} bills.")
        st.caption("Red: a duplicate, or extra of 5% or more, or ₹5,000 or more. Yellow: smaller extra, or something is not clear. Green: correct.")
        if len(over):
            a, b = st.columns([1, 1], gap="large")
            with a:
                st.subheader("Extra charged by vendor")
                st.altair_chart(ui.vendor_chart(over), width="stretch", theme=None)
            with b:
                st.subheader("Ask for your money back")
                top = over.head(100)
                n = st.selectbox("Invoice" if len(over) <= 100 else f"Invoice (100 biggest of {ui.inr(len(over))[1:]})", range(len(top)), format_func=lambda k: f"{top.iloc[k].invoice_no}, {top.iloc[k].vendor}")
                r = top.iloc[n]
                st.html(f'<div class="sum">Extra charged<div class="big">{ui.inr(r.difference)}</div>{r.quantity:g} units billed at ₹{r.unit_price:g}, agreed at ₹{r.agreed_price:g}</div>')
                st.text_area("Draft message. Read it, then send it yourself.", draft_message(r), height=300, key="draft" + r.invoice_no)
        else: st.success("No overcharged bills found so far.")
        st.subheader("All invoices")
        name = {"All": "All", "Red": "! Red", "Yellow": "? Yellow", "Green": "✓ Green"}
        pick = st.segmented_control("Show", list(name), default="All", format_func=name.get, label_visibility="collapsed") or "All"
        find = st.text_input("Find an invoice, vendor or item", placeholder="Type a name or number")
        view = res if pick == "All" else res[res.risk == pick]
        if find.strip():
            hit = lambda c: view[c].str.contains(find.strip(), case=False, regex=False)
            view = view[hit("invoice_no") | hit("vendor") | hit("item")]
        view = view[["risk", "why", "invoice_no", "vendor", "item", "invoice_date", "quantity", "unit_price", "agreed_price", "difference", "proof"]]
        pages = max(1, -(-len(view) // 100))
        page = st.number_input(f"Page (1 to {ui.inr(pages)[1:]}), {ui.inr(len(view))[1:]} bills", 1, pages, 1, key=f"page{pick}{find}{pages}") if pages > 1 else 1
        shown = view.iloc[(page - 1) * 100:page * 100].reset_index(drop=True)
        rupee = lambda t: st.column_config.NumberColumn(t, format="₹%.2f")
        st.dataframe(ui.paint(shown), hide_index=True, width="stretch", height=460, column_config={"risk": "Risk", "why": st.column_config.TextColumn("Why", width="medium"), "invoice_no": "Invoice",
            "vendor": "Vendor", "item": "Item", "invoice_date": st.column_config.DateColumn("Date", format="DD MMM YYYY"), "quantity": st.column_config.NumberColumn("Qty", format="%g"), "unit_price": rupee("Billed price"), "agreed_price": rupee("Agreed price"),
            "difference": rupee("Difference"), "proof": "Proof from chat"})
        if len(view) <= EXCEL_LIMIT: st.download_button("Download as coloured Excel", lambda: to_excel(view), "bill_risk.xlsx")
        else:
            st.download_button("Download full list (CSV)", lambda: to_csv(view), "bill_risk.csv", "text/csv")
            st.caption(f"Coloured Excel works up to {EXCEL_LIMIT:,} bills. Choose Red or search to make the list smaller.")

with timeline:
    rows = store.rows()
    if not rows or res is None: st.info(EMPTY)
    else:
        c1, c2 = st.columns(2)
        v = c1.selectbox("Vendor", sorted({d["vendor"] for d in rows}))
        i = c2.selectbox("Item", sorted({d["item"] for d in rows if d["vendor"] == v}), format_func=lambda x: x or "Item not clear")
        mine = sorted((d for d in rows if d["vendor"] == v and d["item"] == i), key=lambda d: d["said_on"])
        st.altair_chart(ui.price_chart(mine, res[(res.vendor == v) & (res["item"] == i)].invoice_date), width="stretch", theme=None)
        st.caption("The line is the agreed price. Other markers are prices that came up in chat but are not used to check bills.")
        st.html("".join(map(ui.deal_row, mine)))

with accuracy:
    f = DATA / "results.json"
    if f.exists():
        s = json.loads(f.read_text())
        st.subheader("Can it tell a real deal from a discussion?")
        a, b, c = st.columns(3)
        a.metric("Our model", f"{s['agreed_or_not_model']:.0%}", border=True); b.metric("Keyword search", f"{s['agreed_or_not_keywords']:.0%}", border=True)
        c.metric("Our model, when it is sure", f"{s['accuracy_when_sure']:.0%}", border=True)
        st.subheader("Does it find the overcharged bills?")
        st.dataframe(pd.DataFrame([{"Method": k, "Overcharges caught": f"{v['caught']} of {v['real']}", "False alarms": v["false_alarms"],
            "Missed": v["missed"], "Invoices waiting for approval": v["sent_to_person"]} for k, v in s["invoices"].items()]), hide_index=True, width="stretch")
        st.caption("Measured on made-up test chats with wording the model never saw in training. 'With approvals' assumes a person answers every question correctly. Real chats will be harder.")
