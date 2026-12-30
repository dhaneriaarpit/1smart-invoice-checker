"""Choose the confidence limit using training phrases only (whole phrases are held out in each fold)."""
import numpy as np, pandas as pd
from sklearn.model_selection import GroupKFold, cross_val_predict
from .generate_data import DATA
from .model import build, features
d = pd.read_csv(DATA / "messages_train.csv", keep_default_na=False)
X = np.array([features(a, b) for a, b in zip(d.price_message, d.reply)], dtype=object)
P = cross_val_predict(build(), X, d.label, groups=d.reply, cv=GroupKFold(8), method="predict_proba")
pa, lab = P[:, 0], P.argmax(1)
conf = np.where(lab == 0, pa, 1 - pa); ok = (lab == 0) == (d.label == "agreed").values
for t in (.5, .6, .7, .75, .8, .85, .9, .95):
    s = conf >= t
    print(f"limit {t:.2f}: decides {s.mean():.0%} alone, {ok[s].mean():.1%} correct")
