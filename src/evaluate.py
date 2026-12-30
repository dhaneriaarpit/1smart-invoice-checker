"""Compare Smart Invoice Checker with two simple methods on the same unseen data."""
import json, re
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report
from .chat import parse_chat
from .checker import check
from .generate_data import DATA
from .model import predict, train
from .timeline import SURE, Store, read_deals

def keyword(a, b):
    """Simple method 1: any 'yes' word means the price is agreed."""
    yes = re.search(r"\b(ok|okay|yes|done|deal|confirm(ed)?|agreed?|approved|fine|sure|accepted|good)\b", (a + " " + b).lower())
    return ("agreed" if yes else "discussed"), 1.0
def latest(a, b):
    """Simple method 2: the last price mentioned is the price."""
    return "agreed", 1.0

def run(classify, person=False):
    """person=True: someone answers every approval question correctly, using the known truth."""
    store, cat = Store(), json.loads((DATA / "catalogue.json").read_text())
    for v, items in cat.items():
        store.add(read_deals(v, parse_chat((DATA / "chats" / f"{v}.txt").read_text(encoding="utf-8")), items, classify))
    asked = len(store.rows("review"))
    if person:
        truth = pd.read_csv(DATA / "deals_truth.csv")
        for d in store.rows("review"):
            t = truth[(truth.vendor == d["vendor"]) & (truth["item"] == d["item"]) & (truth.price == d["price"]) & (truth.start_date == d["start"])]
            store.decide(d["id"], bool((t.label == "agreed").any()), d["item"], d["price"], d["start"])
    res = check(pd.read_csv(DATA / "invoices.csv"), store).merge(pd.read_csv(DATA / "answers.csv"), on="invoice_no", suffixes=("", "_true"))
    flag, real = res.result == "Overcharged", res.overcharge > 0
    exact = flag & real & ((res.difference - res.overcharge).abs() < .01)
    return store, dict(caught=int((flag & real).sum()), real=int(real.sum()), exact_amount=int(exact.sum()), false_alarms=int((flag & ~real).sum()),
        missed=int((~flag & real & (res.result != "Needs approval first")).sum()),
        sent_to_person=int((res.result == "Needs approval first").sum()), deals_asked=asked)

def main():
    m = train()
    t = pd.read_csv(DATA / "messages_test.csv", keep_default_na=False).drop_duplicates()
    pred = [predict(m, a, b) for a, b in zip(t.price_message, t.reply)]
    kw = [keyword(a, b)[0] for a, b in zip(t.price_message, t.reply)]
    yes = t.label == "agreed"
    lab = [p[0] for p in pred]
    sure = [p[1] >= SURE for p in pred]
    print(classification_report(t.label, lab, digits=3))
    s = {"test_messages": len(t), "accuracy_3_labels": round(accuracy_score(t.label, lab), 3),
         "agreed_or_not_model": round(accuracy_score(yes, [l == "agreed" for l in lab]), 3),
         "agreed_or_not_keywords": round(accuracy_score(yes, [l == "agreed" for l in kw]), 3),
         "share_model_is_sure": round(sum(sure) / len(t), 3),
         "accuracy_when_sure": round(accuracy_score(yes[sure], [l == "agreed" for l, q in zip(lab, sure) if q]), 3)}
    s["invoices"] = {"Smart Invoice Checker": run(lambda a, b: predict(m, a, b))[1],
        "Smart Invoice Checker + approvals": run(lambda a, b: predict(m, a, b), True)[1], "Keyword search": run(keyword)[1], "Latest price": run(latest)[1]}
    (DATA / "results.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))
    bad = pd.DataFrame({"reply": t.reply.values, "true": t.label.values, "pred": lab, "conf": [round(p[1], 2) for p in pred]}).query("true!=pred")
    print(bad.groupby(["reply", "true", "pred"]).conf.agg(["size", "mean"]).sort_values("size", ascending=False).head(25))
if __name__ == "__main__":
    main()
