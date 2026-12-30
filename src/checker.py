"""Compare each invoice with the price that was agreed on its date. Plain arithmetic, no AI.
Works on whole columns at once, so lakhs of invoices take seconds."""
from io import BytesIO
import numpy as np
import pandas as pd

COLUMNS = ["invoice_no", "vendor", "item", "invoice_date", "quantity", "unit_price", "amount"]
RED_SHARE = 0.05     # overcharge of 5% or more of the correct amount
RED_MONEY = 5000     # or ₹5,000 or more
EXCEL_LIMIT = 20_000 # coloured Excel is slow to write above this, so bigger lists download as CSV

def read_dates(col):
    """Indian dates: 05/04/2026 is 5 April. Also reads 2026-04-05, 5 Apr 2026 and real Excel dates."""
    if pd.api.types.is_datetime64_any_dtype(col): return col
    t = col.astype(str).str.strip().str.replace(r"[ T]\d{1,2}:\d{2}.*$", "", regex=True)
    num = t.str.replace(r"[.\-]", "/", regex=True)
    iso, dmy, short = t.str.match(r"\d{4}-\d{1,2}-\d{1,2}$"), num.str.match(r"\d{1,2}/\d{1,2}/\d{4}$"), num.str.match(r"\d{1,2}/\d{1,2}/\d{2}$")
    out = pd.Series(pd.NaT, index=col.index, dtype="datetime64[ns]")
    out[iso] = pd.to_datetime(t[iso], format="%Y-%m-%d", errors="coerce")
    out[dmy] = pd.to_datetime(num[dmy], format="%d/%m/%Y", errors="coerce")
    out[short] = pd.to_datetime(num[short], format="%d/%m/%y", errors="coerce")
    rest = ~(iso | dmy | short) & t.str.contains(r"[A-Za-z]{3}")
    out[rest] = pd.to_datetime(t[rest], format="mixed", dayfirst=True, errors="coerce")
    return out

def clean_invoices(df):
    df = df.rename(columns=lambda c: str(c).strip().lower().replace(" ", "_"))
    missing = [c for c in COLUMNS if c not in df]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    df = df[COLUMNS].reset_index(drop=True)
    for c in ("invoice_no", "vendor", "item"): df[c] = df[c].astype(str).str.strip()
    df["invoice_date"] = read_dates(df["invoice_date"]).dt.normalize().astype("datetime64[ns]")
    for c in ("quantity", "unit_price", "amount"): df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    bad = df.index[df.isna().any(axis=1)]
    if len(bad):
        raise ValueError(f"Unreadable date or number in {len(bad)} row(s), first at row: {', '.join(str(i + 2) for i in bad[:5])}")
    return df

def _latest(inv, deals, by, columns):
    """For every invoice, the last deal that had started by the invoice date."""
    left = inv[["row", "invoice_date"] + by].sort_values("invoice_date", kind="stable")
    if deals.empty:
        return pd.DataFrame({c: pd.Series(index=inv.index, dtype=t) for c, t in columns.items()})
    right = deals.sort_values(["start", "said_on"], kind="stable").drop_duplicates(by + ["start"], keep="last")[by + list(columns)].copy()
    right["on"] = right["start"]
    out = pd.merge_asof(left, right, left_on="invoice_date", right_on="on", by=by)
    return out.set_index("row").sort_index()[list(columns)]

def check(invoices, store):
    inv = clean_invoices(invoices)
    inv["row"], inv["k_item"] = inv.index, inv["item"].str.lower()
    d = pd.DataFrame(store.rows(), columns=["vendor", "item", "price", "start", "said_on", "status", "price_message", "reply"])
    d["start"] = pd.to_datetime(d.start).astype("datetime64[ns]"); d["k_item"] = d["item"].astype(str).str.lower(); d["id"] = d.index
    for c in ("vendor", "k_item"): d[c] = d[c].astype(inv[c].dtype)
    known = _latest(inv, d[d.status == "agreed"], ["vendor", "k_item"], {"price": "float64", "start": "datetime64[ns]", "id": "float64"})
    review = d[d.status == "review"]
    same = _latest(inv, review[review.k_item != ""], ["vendor", "k_item"], {"start": "datetime64[ns]"}).start
    unclear = _latest(inv, review[review.k_item == ""], ["vendor"], {"start": "datetime64[ns]"}).start
    has = known.price.notna()
    waiting = (same.notna() & (~has | (same >= known.start))) | (unclear.notna() & (~has | (unclear >= known.start)))

    inv["agreed_price"] = known.price
    inv["correct_amount"] = (inv.quantity * known.price).round(2)
    inv["difference"] = diff = (inv.amount - inv.correct_amount).round(2)
    text = {i: f'{s}: "{m}"' + (f' → "{r}"' if r else "") for i, s, m, r in zip(d.id, d.said_on, d.price_message, d.reply)}
    inv["proof"] = known.id.map(text).fillna("")
    # One invoice can list several items, so a duplicate needs the same item too.
    double = pd.DataFrame({"v": inv.vendor.str.lower(), "n": inv.invoice_no.str.lower(), "i": inv.k_item}).duplicated()
    inv["result"] = np.select([double, waiting, ~has, diff > .01, diff < -.01],
        ["Duplicate", "Needs approval first", "No agreed price found", "Overcharged", "Undercharged"], "Correct")

    # Money to ask back: the extra on overcharged bills, the full amount of a repeated bill.
    inv["claim"] = np.select([double, inv.result == "Overcharged"], [inv.amount, diff], 0.0)

    # Fixed colour rules, so every colour can be explained.
    share = (diff / inv.correct_amount.where(inv.correct_amount != 0)).fillna(1.0)
    over = inv.result == "Overcharged"
    big = over & ((diff >= RED_MONEY) | (share >= RED_SHARE))
    inv["risk"] = np.select([double | big, inv.result == "Correct"], ["Red", "Green"], "Yellow")
    inv["why"] = inv.result.map({"Duplicate": "Same invoice number twice", "Correct": "Matches the agreed price", "Needs approval first": "A deal is waiting for your decision",
                                 "No agreed price found": "No agreed price in the chat", "Undercharged": "Billed less than agreed"})
    inv.loc[over, "why"] = [f"₹{x:,.0f} extra ({s:.0%})" for x, s in zip(diff[over], share[over])]
    inv.loc[double, "why"] = [f"Same bill twice, ₹{x:,.0f} billed again" for x in inv.amount[double]]
    return inv.drop(columns=["row", "k_item"])

def riskiest_first(res):
    """Red, then yellow, then green; the biggest extra amount first inside each colour."""
    return res.assign(o=res.risk.map({"Red": 0, "Yellow": 1, "Green": 2})).sort_values(["o", "difference"], ascending=[True, False]).drop(columns="o").reset_index(drop=True)

def draft_message(r):
    return (f"Hello,\n\nWe checked invoice {r['invoice_no']} dated {pd.Timestamp(r['invoice_date']):%d %b %Y} for {r['quantity']:g} x {r['item']}.\n"
            f"It was billed at ₹{r['amount']:,.2f}. At our agreed price of ₹{r['agreed_price']:g} per unit, the amount is "
            f"₹{r['correct_amount']:,.2f}. The difference is ₹{r['difference']:,.2f}.\n\nReference: {r['proof']}\n\n"
            "Could you please check and share a credit note or a corrected invoice?\n\nThank you")

def _safe(view):
    """Text that starts like a formula gets a leading quote, so Excel never runs it."""
    view = view.copy()
    for c in ("invoice_no", "vendor", "item", "why", "proof"):
        if c in view: view[c] = view[c].where(~view[c].str[:1].isin(list("=+-@")), "'" + view[c])
    if "invoice_date" in view: view["invoice_date"] = view.invoice_date.dt.strftime("%Y-%m-%d")
    return view

def to_csv(view): return _safe(view).to_csv(index=False).encode("utf-8-sig")

def to_excel(view):
    """Excel file with the same row colours as the app."""
    from openpyxl.styles import Font, PatternFill
    fill = {k: PatternFill("solid", fgColor=c) for k, c in {"Red": "F8C9D3", "Yellow": "FFE9A8", "Green": "CDEFD9"}.items()}
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        _safe(view).to_excel(w, index=False, sheet_name="Bills")
        ws = w.sheets["Bills"]; ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
        for c in ws[1]: c.font = Font(bold=True); ws.column_dimensions[c.column_letter].width = 60 if c.value == "proof" else 36 if c.value == "why" else 17
        for row, level in zip(ws.iter_rows(min_row=2), view.risk):
            for c in row: c.fill = fill[level]
    return buf.getvalue()
