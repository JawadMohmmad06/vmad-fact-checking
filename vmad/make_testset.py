"""Build the frozen Snopes25 test set: rows rated True (196) or False (252) -> 448.

Only `claim` is fed to systems. `body` (the Snopes article) is deliberately dropped:
it is the fact-check itself and must never be used as evidence for test claims.

Usage: python vmad/make_testset.py data_original.xlsx data/snopes25_448.csv
"""
import hashlib
import sys

import pandas as pd

src, dst = sys.argv[1], sys.argv[2]
df = pd.read_excel(src)
df["rating"] = df["rating"].astype(str).str.strip()
df = df[df["rating"].isin(["True", "False"])].copy()

out = pd.DataFrame({
    "id": df.index.map(lambda i: f"snopes25-{i:04d}"),   # row index in data_original.xlsx
    "claim": df["claim"].astype(str).str.strip(),
    "date": pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d"),
    "gold": df["rating"].map({"True": "REAL", "False": "FAKE"}),
    "url": df["url"],   # reference only; never given to the system
})

counts = out["gold"].value_counts().to_dict()
assert len(out) == 448 and counts == {"FAKE": 252, "REAL": 196}, counts
assert out["id"].is_unique

out.to_csv(dst, index=False)
digest = hashlib.sha256(open(dst, "rb").read()).hexdigest()[:16]
print(f"wrote {dst}: {len(out)} claims {counts}, sha256[:16]={digest}")
