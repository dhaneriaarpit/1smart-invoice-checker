"""Colours, cards, chat bubbles and charts for the app. No business logic here."""
from datetime import date
from html import escape
import altair as alt
import pandas as pd

INK, TEAL, BLUE, AMBER, CORAL, GREY = "#1B2350", "#0B7A75", "#2F4BC7", "#D98A00", "#C8234F", "#7A84A6"
STATUS = {"agreed": ("Agreed", BLUE, "✓"), "review": ("Needs approval", AMBER, "?"),
          "discussed": ("Only discussed", GREY, "…"), "rejected": ("Not agreed", CORAL, "✕")}

CSS = """<style>
.block-container{padding-top:1.6rem;max-width:1180px}
.hero{background:#1B2350;color:#fff;border-radius:22px;padding:34px 38px;display:grid;grid-template-columns:1.1fr 1fr;gap:36px;align-items:center}
.hero h1{font-size:2.7rem;line-height:1.08;margin:0 0 12px;padding:0;color:#fff;letter-spacing:-.02em}
.hero p{font-size:1.08rem;margin:0;color:#D3DBF7;max-width:34ch}
.demo{display:grid;gap:10px}
.bub{padding:10px 15px;border-radius:16px;max-width:85%;width:fit-content;line-height:1.4;overflow-wrap:anywhere;color:#1B2350}
.bub small{display:block;font-size:.78rem;opacity:.75;margin-bottom:1px}
.l{background:#fff;border:1px solid #D5DDF0;border-bottom-left-radius:4px}
.r{background:#CFF3E4;border-bottom-right-radius:4px;margin-left:auto}
.verdict{background:#FFC83D;color:#1B2350;border-radius:14px;padding:12px 16px;display:flex;justify-content:space-between;gap:12px;align-items:center;font-weight:600}
.verdict b{font-size:1.5rem;white-space:nowrap}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:4px 0}
.card{border-radius:18px;padding:18px 20px;color:#fff}
.card span{font-size:.98rem;display:block}.card b{font-size:2.1rem;line-height:1.2;display:block}
.chat{background:#EAF0FB;border-radius:14px;padding:14px;display:grid;gap:9px}
.head{font-weight:700;font-size:1.08rem;margin-bottom:8px}.head span{font-weight:400;color:#56608A}
.why{background:#FFF0C7;color:#5B3D00;border-radius:8px;padding:5px 11px;width:fit-content;margin-top:10px;font-size:.93rem}
.row{display:grid;grid-template-columns:120px 1fr 160px;gap:14px;align-items:center;padding:13px 0;border-bottom:1px solid #E2E8F6}
.row .p{font-size:1.3rem;font-weight:700}.row .p small{display:block;font-size:.82rem;font-weight:400;color:#56608A}
.pill{color:#fff;border-radius:99px;padding:5px 13px;font-size:.9rem;font-weight:600;width:fit-content;white-space:nowrap}
.cards.three{grid-template-columns:repeat(3,1fr);margin-top:14px}
.chat.big{padding:26px;font-size:1.25rem;gap:14px}
.ans{display:grid;grid-template-columns:1fr auto;padding:9px 14px;border-radius:12px;margin-bottom:8px}
.ans span{grid-row:2;font-size:.93rem}.ans i{font-style:normal;font-weight:700;grid-row:1/3;grid-column:2;align-self:center}
.ans.ok{background:#DDE5FF}.ans.no{background:#FDE8EE}
.wall{display:grid;grid-template-columns:repeat(auto-fill,minmax(36px,1fr));gap:5px;margin:6px 0 4px}
.wall div{height:36px;border-radius:8px;display:grid;place-items:center;font-weight:700;font-size:1rem}
.lights{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.light{border-radius:18px;padding:16px 20px;display:grid;grid-template-columns:auto 1fr;gap:2px 16px;align-items:center}
.light b{font-size:2.3rem;line-height:1;grid-row:1/3}.light strong{font-size:1.08rem}.light span{font-size:.95rem}
@media(max-width:800px){.lights{grid-template-columns:1fr}}
.sum{border-radius:16px;background:#FDE8EE;padding:18px 20px;margin-bottom:10px}
.sum .big{font-size:2.1rem;font-weight:700;color:#B01C43;line-height:1.2}
[data-testid=stTabs] [role=tab]{padding:8px 16px;border-radius:99px;height:auto}
[data-testid=stTabs] [role=tab][aria-selected=true]{background:#0B7A75}
[data-testid=stTabs] [role=tab][aria-selected=true] *{color:#fff!important}
[data-testid=stTabs] [role=tab]:after,[data-testid=stTabs] .react-aria-SelectionIndicator,[data-baseweb=tab-highlight],[data-baseweb=tab-border]{display:none!important}
[data-testid=stTabs] [role=tablist]{border-bottom:0;box-shadow:none;gap:4px}
@media(max-width:800px){.hero{grid-template-columns:1fr;padding:24px}.hero h1{font-size:2rem}.cards{grid-template-columns:1fr 1fr}.row{grid-template-columns:1fr}}
</style>"""

HERO = """<div class="hero"><div><h1>Smart Invoice Checker</h1>
<p>Finds bills that charge more than the price you agreed to in chat, and shows the message that proves it.</p></div>
<div class="demo"><div class="bub l"><small>Vendor, 5 March</small>OK, ₹95 is final from 10 March.</div>
<div class="bub r"><small>Invoice, 20 March</small>600 units at ₹100 = ₹60,000</div>
<div class="verdict"><span>You were charged extra</span><b>₹3,000</b></div></div></div>"""

def inr(x):
    """1234567 -> ₹12,34,567"""
    s = str(int(round(abs(x)))); head, tail = s[:-3], s[-3:]
    parts = []
    while head: parts.insert(0, head[-2:]); head = head[:-2]
    return ("-" if x < 0 else "") + "₹" + ",".join(parts + [tail])

def nice(d):
    d = date.fromisoformat(str(d)); return f"{d.day} {d:%b %Y}"

def bubbles(first, reply):   # chat text is untrusted, so it is always escaped
    return (f'<div class="bub l">{escape(first)}</div>' +
            (f'<div class="bub r">{escape(reply)}</div>' if reply else '<div class="bub r"><em>No reply</em></div>'))

def cards(total, over, money, waiting):
    box = lambda c, t, v: f'<div class="card" style="background:{c}"><span>{t}</span><b>{v}</b></div>'
    return ('<div class="cards">' + box("#2F4BC7", "Invoices checked", inr(total)[1:]) + box("#C8234F", "Overcharged", inr(over)[1:])
            + box(TEAL, "Money to claim back", inr(money)) + box("#9A5F00", "Waiting for approval", inr(waiting)[1:]) + "</div>")

def deal_head(d): return f'<div class="head">{escape(d["vendor"])} <span>{nice(d["said_on"])}</span></div>'
def deal_card(d):
    return deal_head(d) + f'<div class="chat">{bubbles(d["price_message"], d["reply"])}</div><div class="why">Why we ask: {escape(d["reason"])}</div>'

def deal_row(d):
    name, colour, icon = STATUS[d["status"]]
    who = "decided by you" if d["decided_by"] == "person" else f"model {d['confidence']:.0%} sure"
    text = colour if d["status"] != "review" else "#9A5F00"
    text = "#5F698C" if d["status"] == "discussed" else text
    return (f'<div class="row"><div class="p">₹{d["price"]:g}<small>from {nice(d["start"])}</small></div><div class="demo">{bubbles(d["price_message"], d["reply"])}</div>'
            f'<div><div class="pill" style="background:{text}">{icon} {name}</div><small>{who}</small></div></div>')

def _style(c, h):
    return (c.properties(height=h, width="container").configure_view(stroke=None)
            .configure_axis(labelColor="#56608A", titleColor="#56608A", gridColor="#E2E8F6", domainColor="#C4CEE6", tickColor="#C4CEE6", labelFontSize=13, titleFontSize=13, titleFontWeight="normal")
            .configure_legend(labelColor=INK, labelFontSize=13, symbolSize=130, orient="top", title=None))

def vendor_chart(over):
    d = over.groupby("vendor", as_index=False).agg(money=("difference", "sum"), bills=("invoice_no", "count"))
    d = d.nlargest(12, "money"); d["label"] = d.money.map(inr)
    b = alt.Chart(d).encode(y=alt.Y("vendor:N", sort="-x", title=None, axis=alt.Axis(labelLimit=200, ticks=False, domain=False, labelPadding=8)),
        x=alt.X("money:Q", title=None, axis=None, scale=alt.Scale(domain=[0, d.money.max() * 1.45])),
        tooltip=[alt.Tooltip("vendor", title="Vendor"), alt.Tooltip("label", title="Extra charged"), alt.Tooltip("bills", title="Invoices")])
    return _style(b.mark_bar(color=CORAL, size=20, cornerRadiusEnd=4) + b.mark_text(align="left", dx=7, color=INK, fontSize=13).encode(text="label"), 34 * len(d) + 10)

def price_chart(rows, bills):
    """Agreed price as a step line, every price that came up as a marker."""
    r = pd.DataFrame(rows); r["day"] = pd.to_datetime(r.start); r["Decision"] = r.status.map(lambda s: STATUS[s][0])
    r["price_label"] = r.price.map(lambda p: f"₹{p:g}")
    ag = r[r.status == "agreed"].sort_values(["day", "said_on"]).drop_duplicates("day", keep="last")[["day", "price"]]
    layers = []
    y = alt.Y("price:Q", title="Price per unit (₹)", scale=alt.Scale(zero=False, padding=20))
    x = alt.X("day:T", title=None, axis=alt.Axis(format="%b", tickCount="month", grid=False))
    if len(ag):
        end = max([r.day.max()] + list(pd.to_datetime(bills)))
        ag = pd.concat([ag, pd.DataFrame([{"day": end, "price": ag.price.iloc[-1]}])])
        layers.append(alt.Chart(ag).mark_line(interpolate="step-after", color=BLUE, strokeWidth=2.5).encode(x=x, y=y))
    present = [s for s in STATUS if s in set(r.status)]
    names = [STATUS[s][0] for s in present]
    shapes = dict(agreed="circle", review="diamond", discussed="square", rejected="triangle-down")
    layers.append(alt.Chart(r).mark_point(filled=True, size=170, opacity=1, stroke="white", strokeWidth=2).encode(x=x, y=y,
        color=alt.Color("Decision:N", scale=alt.Scale(domain=names, range=[STATUS[s][1] for s in present])),
        shape=alt.Shape("Decision:N", scale=alt.Scale(domain=names, range=[shapes[s] for s in present])),
        tooltip=[alt.Tooltip("price_label", title="Price"), "Decision", alt.Tooltip("day:T", title="Starts on", format="%d %b %Y"), alt.Tooltip("price_message", title="Message"), alt.Tooltip("reply", title="Reply")]))
    return _style(alt.layer(*layers), 280)

RISK = {"Red": ("#C8234F", "#FFFFFF", "!", "#FBD9E1"), "Yellow": ("#FFC83D", "#3D2A00", "?", "#FFF1C9"), "Green": ("#15803D", "#FFFFFF", "✓", "#DDF4E5")}

def lights(res):
    text = {"Red": ("Red: high risk", "Act on these first"), "Yellow": ("Yellow: check it", "Small extra or not clear yet"), "Green": ("Green: good", "Matches the agreed price")}
    n = res.risk.value_counts()
    return '<div class="lights">' + "".join(f'<div class="light" style="background:{RISK[k][0]};color:{RISK[k][1]}"><b>{inr(n.get(k, 0))[1:]}</b><strong>{RISK[k][2]} {t}</strong><span>{d}</span></div>'
                                            for k, (t, d) in text.items()) + "</div>"

WALL = 400
def wall(ordered):
    """One box per bill, red first. For big files each box is a group of bills. The sign means colour is never the only clue."""
    box = lambda k, t="": f'<div title="{t}" style="background:{RISK[k][0]};color:{RISK[k][1]}">{RISK[k][2]}</div>'
    if len(ordered) <= WALL:
        body = "".join(box(r.risk, f"{escape(r.invoice_no)}, {escape(r.vendor)}: {escape(r.why)}") for r in ordered.itertuples())
    else:
        n = ordered.risk.value_counts()
        body = "".join(box(k, f"{inr(n[k])[1:]} bills") * max(1, round(200 * n[k] / len(ordered))) for k in RISK if n.get(k, 0))
    return f'<div class="wall">{body}</div>'

def paint(view):
    return view.style.apply(lambda r: [f"background-color:{RISK[r.risk][3]};color:{INK}"] * len(r), axis=1)
