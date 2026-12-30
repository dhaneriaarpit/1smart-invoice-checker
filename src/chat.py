"""Read WhatsApp exports and pull price, item and start date out of messages."""
import calendar, re
from dataclasses import dataclass
from datetime import date, datetime

@dataclass
class Message:
    when: datetime
    sender: str
    text: str

LINE = re.compile(r"^\[?(\d{1,2})/(\d{1,2})/(\d{2,4}),\s+(\d{1,2}):(\d{2})(?::\d{2})?\s*([AaPp][Mm])?\]?\s*(?:-\s*)?([^:]+?):\s(.*)$")
NUM = r"(\d[\d,]*(?:\.\d{1,2})?)"
PRICE = re.compile(rf"(?:₹|\brs\.?|\binr)\s*{NUM}|\b{NUM}\s*(?:rs\b|rupees\b|/-|per (?:unit|piece|kg|box)\b)", re.I)
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
START = r"(?:from|effective|starting|w\.?e\.?f\.?)\s+(?:the\s+)?"

def parse_chat(text):
    """DD/MM/YYYY WhatsApp export -> messages. Continuation lines are joined."""
    out = []
    for raw in text.splitlines():
        line = re.sub(r"[\u200e\u200f\ufeff]", "", raw).replace("\u202f", " ").strip()
        m = LINE.match(line)
        if m:
            d, mo, y, h, mi, ap, who, body = m.groups()
            y, h = int(y) + (2000 if len(y) == 2 else 0), int(h)
            if ap:
                h = h % 12 + (12 if ap.lower() == "pm" else 0)
            try:
                out.append(Message(datetime(y, int(mo), int(d), h, int(mi)), who.strip(), body.strip()))
            except ValueError:
                continue
        elif out and line and not re.match(r"^\[?\d{1,2}/\d{1,2}/\d{2,4},", line):
            out[-1].text += " " + line
    return out

def find_price(text):
    """Return (price, is_clear). '₹100 to ₹95' and '₹95 instead of ₹100' both give 95."""
    hits = [(m.start(), float((m.group(1) or m.group(2)).replace(",", ""))) for m in PRICE.finditer(text)]
    if not hits:
        return None, False
    if len({p for _, p in hits}) == 1:
        return hits[0][1], True
    low = text.lower()
    new = [p for s, p in hits if re.search(r"\bto\s*$", low[:s])]
    if len(new) == 1:
        return new[0], True
    keep = [p for s, p in hits if not re.search(r"(instead of|not|old rate|down from|up from)\s*$", low[:s])]
    if len(set(keep)) == 1:
        return keep[0], True
    return hits[-1][1], False

def find_start(text, sent):
    """Return (start_date, is_clear). With no date in the text the message date is used."""
    low = text.lower()
    y = None
    m = re.search(START + r"(\d{1,2})(?:st|nd|rd|th)?\s+" + MON + r"(?:\s+(\d{4}))?", low)
    if m:
        d, mo, y = int(m[1]), MONTHS[m[2]], m[3]
    else:
        m = re.search(START + MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b", low)
        if m:
            mo, d = MONTHS[m[1]], int(m[2])
        else:
            m = re.search(START + r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", low)
            if m:
                d, mo, y = int(m[1]), int(m[2]), m[3]
    if m:
        try:
            when = date(int(y) if y else sent.year, mo, d)
        except ValueError:
            return sent, False
        if not y and (sent - when).days > 180:   # "from 1 January" written in December
            when = when.replace(year=when.year + 1)
        return when, True
    if re.search(START + r"next month", low):
        return date(sent.year + sent.month // 12, sent.month % 12 + 1, 1), True
    if re.search(START + r"(today|now)", low):
        return sent, True
    if re.search(START + r"(next|this|tomorrow|mon|tue|wed|thu|fri|sat|sun|" + MON[1:-7] + r")", low):
        return sent, False                        # a start date exists but we cannot read it
    return sent, True

def find_item(text, catalogue):
    low = text.lower()
    hits = [i for i in catalogue if re.search(r"\b" + re.escape(i.lower()) + r"\b", low)]
    return hits[0] if len(hits) == 1 else None

def normalise(text, catalogue=()):
    """Hide numbers and names so the model learns meaning, not specific prices."""
    t = text.lower()
    for i in catalogue:
        t = re.sub(r"\b" + re.escape(i.lower()) + r"\b", "itemx", t)
    t = PRICE.sub(" pricex ", t)
    t = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)?\s+" + MON + r"\b", "datex", t)
    return re.sub(r"\d+", "numx", t).replace("₹", " ")
