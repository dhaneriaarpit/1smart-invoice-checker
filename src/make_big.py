"""Make a large practice file: python -m src.make_big 200000"""
import sys
import numpy as np, pandas as pd
from .generate_data import DATA

def big(n, seed=1):
    """Returns (invoices, correct overcharge for each one)."""
    rng = np.random.default_rng(seed)
    base = pd.read_csv(DATA / "invoices.csv").merge(pd.read_csv(DATA / "answers.csv"), on="invoice_no")
    right = base.correct_amount / base.quantity
    pick = rng.integers(0, len(base), n)
    df = base.iloc[pick].reset_index(drop=True)
    df["invoice_no"] = [f"BIG-{i}" for i in range(1, n + 1)]
    df["quantity"] = rng.integers(2, 80, n) * 10
    df["amount"] = df.quantity * df.unit_price
    extra = (df.amount - df.quantity * right.to_numpy()[pick]).clip(lower=0).round(2)
    return df[["invoice_no", "vendor", "item", "invoice_date", "quantity", "unit_price", "amount"]], extra

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200_000
    out = DATA / f"big_{n}.csv"
    big(n)[0].to_csv(out, index=False)
    print(f"{out} ({out.stat().st_size / 1e6:.0f} MB)")
