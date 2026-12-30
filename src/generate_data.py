"""Create labelled messages, vendor chats and invoices with known answers."""
import csv, json, random
from datetime import date, datetime, timedelta
from pathlib import Path
from .phrases import ASK, CONFIRM, REPLY

DATA = Path(__file__).resolve().parent.parent / "data"
VENDORS = {
 "Apex Packaging": ["Carton Box", "Bubble Wrap"], "Bright Stationers": ["Copier Paper", "Marker Pen"],
 "Coastal Chemicals": ["Floor Cleaner", "Hand Wash"], "Delta Hardware": ["Steel Bolt", "Hinge"],
 "Evergreen Textiles": ["Cotton Cloth", "Uniform Shirt"], "Falcon Electricals": ["LED Bulb", "Copper Wire"],
 "Galaxy Printers": ["Brochure", "Visiting Card"], "Horizon Foods": ["Tea Powder", "Sugar Pack"],
 "Indus Plastics": ["Storage Bin", "Water Bottle"], "Jupiter Tools": ["Drill Bit", "Safety Glove"]}
ITEMS = [i for v in VENDORS.values() for i in v]
BUYER = "Sunrise Stores"
money = lambda p: f"₹{p:,}"
day = lambda d: f"{d.day} {d:%B}"

def labelled(rng, split, n):
    rows = []
    for label, pool in REPLY.items():
        for _ in range(n):
            d = f" from {day(date(2026, 1, 1) + timedelta(rng.randrange(330)))}" if rng.random() < .5 else ""
            f = dict(p=money(rng.randrange(20, 900)), item=rng.choice(ITEMS), d=d)
            kind = rng.random()
            if label == "agreed" and kind < .2:
                o, r = rng.choice(CONFIRM[split]), rng.choice(["", "Thanks.", "Noted."])
            elif label == "discussed" and kind < .12:
                o, r = rng.choice(ASK[split]), ""
            else:
                o, r = rng.choice(ASK[split]), rng.choice(pool[split])
            rows.append([o.format(**f), r, label])
    rng.shuffle(rows)
    return rows

def main():
    rng = random.Random(42)
    (DATA / "chats").mkdir(parents=True, exist_ok=True)
    for split, n in (("train", 500), ("test", 150)):
        with open(DATA / f"messages_{split}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["price_message", "reply", "label"]); w.writerows(labelled(rng, split, n))

    truth, invoices, no = [], [], 1001
    for vendor, items in VENDORS.items():
        msgs, deals = [], {}
        def say(when, who, text): msgs.append((when, who, text))
        for k, item in enumerate(items):
            price = rng.randrange(40, 400)
            t = datetime(2026, 1, 2 + k, 10, rng.randrange(60))
            say(t, vendor, rng.choice(CONFIRM["test"]).format(p=money(price), item=item, d=""))
            say(t + timedelta(minutes=9), BUYER, "Thanks.")
            deals[item] = [(t.date(), price)]
            truth.append([vendor, item, price, t.date(), "agreed"])
        for step in range(8):                       # alternate items through the year
            item = items[step % 2]
            t = datetime(2026, 2, 1, 11, rng.randrange(60)) + timedelta(days=step * 25 + rng.randrange(8))
            cur = deals[item][-1][1]
            new = max(10, round(cur * rng.choice([.85, .88, .9, .93, .95, 1.06, 1.1])))
            if new == cur: new -= 1
            label = rng.choice(["agreed", "discussed", "rejected"])
            start = t.date() + timedelta(days=rng.randrange(1, 9)) if rng.random() < .6 else t.date()
            d = f" from {day(start)}" if start != t.date() else ""
            who, other = (vendor, BUYER) if new > cur else (BUYER, vendor)
            opener = rng.choice([o for o in ASK["test"] if "{d}" in o or not d])
            if new > cur: opener = "We are revising {item} to {p}{d}."
            say(t, who, opener.format(p=money(new), item=item, d=d))
            if label != "discussed" and rng.random() < .3:
                say(t + timedelta(minutes=20), other, rng.choice(REPLY["discussed"]["test"]))
            say(t + timedelta(hours=3), other, rng.choice(REPLY[label]["test"]))
            truth.append([vendor, item, new, start, label])
            if label == "agreed": deals[item].append((start, new))
        msgs.sort(key=lambda m: m[0])
        with open(DATA / "chats" / f"{vendor}.txt", "w", encoding="utf-8") as fh:
            for when, who, text in msgs:
                fh.write(f"{when:%d/%m/%Y, %I:%M} {when:%p} - {who}: {text}\n".replace("AM -", "am -").replace("PM -", "pm -"))
        for _ in range(20):
            item = rng.choice(items)
            d = date(2026, 1, 6) + timedelta(rng.randrange(230))
            hist = [x for x in deals[item] if x[0] <= d]
            right = hist[-1][1]
            rate = right
            if rng.random() < .25:                  # planted error: old higher rate or a small extra
                older = [p for _, p in hist[:-1] if p > right]
                rate = rng.choice(older) if older else right + max(1, round(right * rng.choice([.04, .08])))
            q = rng.randrange(20, 800, 10)
            invoices.append([f"INV-{no}", vendor, item, d, q, rate, q * rate, q * right]); no += 1
    invoices.sort(key=lambda r: r[3])
    with open(DATA / "invoices.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["invoice_no", "vendor", "item", "invoice_date", "quantity", "unit_price", "amount"])
        w.writerows(r[:7] for r in invoices)
    with open(DATA / "answers.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["invoice_no", "correct_amount", "overcharge"])
        w.writerows([r[0], r[7], max(0, r[6] - r[7])] for r in invoices)
    with open(DATA / "deals_truth.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["vendor", "item", "price", "start_date", "label"]); w.writerows(truth)
    (DATA / "catalogue.json").write_text(json.dumps(VENDORS, indent=1))
    print(len(invoices), "invoices,", sum(r[6] > r[7] for r in invoices), "overcharged, Rs",
          sum(max(0, r[6]-r[7]) for r in invoices), "|", len(truth), "price discussions")

if __name__ == "__main__":
    main()
