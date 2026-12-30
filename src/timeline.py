"""Deal Timeline: turn chats into a dated price history, keeping every old price."""
import hashlib, sqlite3
from dataclasses import dataclass
from datetime import date, timedelta
from .chat import find_item, find_price, find_start
from .model import predict

SURE = 0.75        # chosen with src.tune on training data; below this a person decides
REPLY_DAYS = 14    # a "yes" that comes later than this is about something else
BIG_CHANGE = 0.30  # a price move larger than 30% always goes to a person

@dataclass
class Deal:
    vendor: str; item: str; price: float; start: date; said_on: date
    status: str        # agreed | review | discussed | rejected
    confidence: float; reason: str; price_message: str; reply: str

def read_deals(vendor, messages, catalogue, classify, sure=SURE, read_words=None):
    """classify(price_message, reply) -> (label, confidence). read_words(text) -> price or None (optional LLM)."""
    deals, last_item, current = [], None, {}
    for i, m in enumerate(messages):
        last_item = find_item(m.text, catalogue) or last_item
        price, price_clear = find_price(m.text)
        by_llm = False
        if price is None and read_words:
            price = read_words(m.text)
            by_llm = price_clear = price is not None
        if price is None:
            continue
        item = find_item(m.text, catalogue) or last_item or (catalogue[0] if len(catalogue) == 1 else None)
        start, start_clear = find_start(m.text, m.when.date())
        # Follow the other side's replies until a different price comes up (that message still counts as a reply).
        label, conf, reply = *classify(m.text, ""), ""
        decided = label in ("agreed",)
        for j in range(i + 1, len(messages)):
            n = messages[j]
            if n.when - m.when > timedelta(days=REPLY_DAYS):
                break
            other_price = find_price(n.text)[0]
            other_item = find_item(n.text, catalogue)
            if other_item and item and other_item != item:
                break
            if n.sender != m.sender:
                l, c = classify(m.text, n.text)
                if l != "discussed":
                    label, conf, reply, decided = l, c, n.text, True
                elif not decided:
                    label, conf, reply = l, c, n.text
                if other_price == price:
                    s, ok = find_start(n.text, n.when.date())
                    if s != n.when.date() or not ok:
                        start, start_clear = s, ok
            if other_price is not None and other_price != price:
                break
        why = ["Price in words, read by the LLM"] if by_llm else []
        if conf < sure: why.append("Model is not sure")
        if label == "agreed":
            if item is None: why.append("Item is not clear")
            if not price_clear: why.append("More than one price in the message")
            if not start_clear: why.append("Start date is not clear")
            old = current.get(item)
            if old and abs(price - old) / old > BIG_CHANGE: why.append(f"Large change from ₹{old:g}")
        status = "review" if why else label
        if status == "agreed": current[item] = price
        deals.append(Deal(vendor, item or "", price, start, m.when.date(), status, conf, "; ".join(why), m.text, reply))
    return deals

def read_deals_fast(vendor, messages, catalogue, classify_many, **k):
    """Same result as read_deals, but the model sees all message pairs in one batch."""
    pairs = {}
    read_deals(vendor, messages, catalogue, lambda a, b: pairs.setdefault((a, b), ("discussed", 0.0)), **k)
    answers = dict(zip(pairs, classify_many(list(pairs)))) if pairs else {}
    return read_deals(vendor, messages, catalogue, lambda a, b: answers[(a, b)], **k)

class Store:
    """SQLite storage. Every query uses parameters, never string building."""
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.version = 0     # goes up on every change, so saved results know when they are old
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS deals(id TEXT PRIMARY KEY, vendor TEXT, item TEXT, price REAL,
            start TEXT, said_on TEXT, status TEXT, confidence REAL, reason TEXT, price_message TEXT, reply TEXT, decided_by TEXT)""")

    def add(self, deals):
        """Re-uploading a chat refreshes model decisions but never overwrites a person's decision."""
        for d in deals:
            key = hashlib.sha256(f"{d.vendor}|{d.said_on}|{d.price}|{d.price_message}".encode()).hexdigest()[:16]
            self.db.execute("""INSERT INTO deals VALUES(?,?,?,?,?,?,?,?,?,?,?,'model') ON CONFLICT(id) DO UPDATE SET
                item=excluded.item, start=excluded.start, status=excluded.status, confidence=excluded.confidence,
                reason=excluded.reason, reply=excluded.reply WHERE decided_by='model'""",
                (key, d.vendor, d.item, d.price, str(d.start), str(d.said_on), d.status, d.confidence, d.reason, d.price_message, d.reply))
        self.db.commit(); self.version += 1

    def decide(self, key, approve, item, price, start):
        self.db.execute("UPDATE deals SET status=?, item=?, price=?, start=?, decided_by='person' WHERE id=?",
                        ("agreed" if approve else "rejected", item, float(price), str(start), key))
        self.db.commit(); self.version += 1

    def rows(self, status=None):
        q, a = "SELECT * FROM deals", ()
        if status: q, a = q + " WHERE status=?", (status,)
        return [dict(r) for r in self.db.execute(q + " ORDER BY vendor, item, start, said_on", a)]

    def price_on(self, vendor, item, day):
        r = self.db.execute("""SELECT * FROM deals WHERE vendor=? AND item=? COLLATE NOCASE AND status='agreed' AND start<=?
            ORDER BY start DESC, said_on DESC LIMIT 1""", (vendor, item, str(day))).fetchone()
        return dict(r) if r else None

    def waiting(self, vendor, item, day):
        """Unclear deals that could change the right price for this invoice."""
        known = self.price_on(vendor, item, day)
        return self.db.execute("""SELECT COUNT(*) FROM deals WHERE vendor=? AND (item=? COLLATE NOCASE OR item='') AND status='review'
            AND start<=? AND start>=?""", (vendor, item, str(day), known["start"] if known else "")).fetchone()[0]

    def clear(self):
        self.db.execute("DELETE FROM deals"); self.db.commit(); self.version += 1
