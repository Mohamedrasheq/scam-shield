"""
Step 2c, part 1: split the rows that need a teacher re-check into small batch files.

Reads  data/processed/clean_v2.csv (rows with needs_review = True)
Writes review/batches/batch_001.csv ... (columns: id, text, current_label, current_family, channel, origin)
The id is a hash of the text, so results still match after clean_data_v2.py is run again.

Run: .venv/bin/python review/make_batches.py
"""

import hashlib
from pathlib import Path

import pandas as pd

BATCH_SIZE = 200
MAX_CHARS = 1500           # long emails: the start is enough to judge, and keeps batches small
OUT = Path("review/batches")


def row_id(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


if __name__ == "__main__":
    df = pd.read_csv("data/processed/clean_v2.csv", keep_default_na=False)
    todo = df[df["needs_review"].astype(str) == "True"].copy()
    todo["id"] = todo["text"].map(row_id)
    todo = todo.drop_duplicates("id")
    todo["text"] = todo["text"].str.slice(0, MAX_CHARS)
    todo = todo.rename(columns={"label": "current_label", "family": "current_family"})
    todo = todo.sample(frac=1, random_state=7)          # mix sources inside each batch
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("batch_*.csv"):
        old.unlink()
    cols = ["id", "text", "current_label", "current_family", "channel", "origin"]
    n = 0
    for n, start in enumerate(range(0, len(todo), BATCH_SIZE), 1):
        todo.iloc[start:start + BATCH_SIZE][cols].to_csv(OUT / f"batch_{n:03d}.csv", index=False)
    print(f"{len(todo):,} rows -> {n} batches of up to {BATCH_SIZE} in {OUT}/")
