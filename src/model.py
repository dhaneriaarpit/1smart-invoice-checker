"""Agreement detection: was a price agreed, only discussed, or rejected?"""
from pathlib import Path
import joblib, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union
from .chat import normalise
from .generate_data import DATA, ITEMS

MODEL = DATA.parent / "models" / "agreement.joblib"

def features(price_message, reply, items=ITEMS):
    """Prefix words with their side of the conversation: 'ok' in a reply is not 'ok' in a question."""
    side = lambda text, tag: " ".join(tag + w for w in normalise(text, items).replace("?", " qmark ").replace("'", "").replace(".", " ").replace(",", " ").split())
    return side(price_message, "a_") + " | " + (side(reply, "b_") or "b_silent")

def build():
    return make_pipeline(make_union(
        TfidfVectorizer(token_pattern=r"\S+", ngram_range=(1, 3), sublinear_tf=True),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        LogisticRegression(C=10, max_iter=2000, class_weight="balanced"))

def train(extra=None):
    df = pd.read_csv(DATA / "messages_train.csv", keep_default_na=False)
    if extra is not None and len(extra):
        df = pd.concat([df, extra], ignore_index=True)
    X = [features(a, b) for a, b in zip(df.price_message, df.reply)]
    m = build().fit(X, df.label)
    MODEL.parent.mkdir(exist_ok=True)
    joblib.dump(m, MODEL)
    return m

def load():
    return joblib.load(MODEL) if MODEL.exists() else train()

def predict(model, price_message, reply, items=ITEMS):
    """Return (label, confidence). Confidence answers one question: was the price agreed or not?"""
    p = dict(zip(model.classes_, model.predict_proba([features(price_message, reply, items)])[0]))
    label = max(p, key=p.get)
    return label, float(p["agreed"] if label == "agreed" else 1 - p["agreed"])

def predict_many(model, pairs, items=ITEMS):
    P = model.predict_proba([features(a, b, items) for a, b in pairs])
    k, best = list(model.classes_).index("agreed"), P.argmax(1)
    return [(model.classes_[b], float(p[k] if b == k else 1 - p[k])) for p, b in zip(P, best)]

if __name__ == "__main__":
    train(); print("saved", MODEL)
