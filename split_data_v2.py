"""
v2: merge every cleaned source and split into train / validation / test (3 labels: safe / spam / scam).

Inputs (data/processed/):
  clean_v2_reviewed.csv       IMC, Mishra & Soni, NCSU, Nazario (real) + IMC translations + older written messages
  enron_safe_v2.csv           real Enron work emails (safe)
  enron_spam_reviewed_v2.csv  real Enron spam emails, teacher-reviewed (spam / scam)
  generated_v2_checked.csv    written gap-fill messages (sms / chat / email), label-checked

Rules:
  - Validation and test: REAL messages only (origin = real). Translated and written messages: train only.
  - Real messages: 80% train, 10% validation, 10% test, same label / channel / source mix in each.
  - Messages that share a template (same wording once names, brands and numbers are masked) stay in the
    same split, so a campaign seen in training can't reappear in the test set.
  - Fixed seed: the same split every run.

Output: data/splits_v2/train.csv, val.csv, test.csv (+ split_report.txt)
Run: .venv/bin/python split_data_v2.py
"""

import re
import sys
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, "generation")
from sameness import skeleton                                  # noqa: E402

SEED = 42
P, OUT = Path("data/processed"), Path("data/splits_v2")
COLS = ["text", "label", "family", "channel", "origin", "source"]
lines = []


def log(s=""):
    print(s)
    lines.append(s)


parts = [pd.read_csv(P / f, keep_default_na=False)[COLS] for f in
         ("clean_v2_reviewed.csv", "enron_safe_v2.csv", "enron_spam_reviewed_v2.csv", "generated_v2_checked.csv")]
df = pd.concat(parts, ignore_index=True)
df["label"] = df["label"].str.strip().str.lower()
assert set(df["label"]) <= {"safe", "spam", "scam"}, set(df["label"])

# exact duplicates across files (keep the first: real files come first)
key = df["text"].str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
n = len(df)
df = df[~key.duplicated()].reset_index(drop=True)
log(f"merged {n:,} rows, removed {n - len(df):,} exact duplicates across files -> {len(df):,}")

# template groups: first 15 words of the masked skeleton
df["group"] = [" ".join(skeleton(t).split()[:15]) for t in df["text"]]

real = df[df["origin"] == "real"].copy()
other = df[df["origin"] != "real"]
strata = real["label"] + "_" + real["channel"] + "_" + real["source"]
folds = list(StratifiedGroupKFold(n_splits=10, shuffle=True, random_state=SEED).split(real, strata, real["group"]))
test_idx, val_idx = folds[0][1], folds[1][1]
real["split"] = "train"
real.iloc[test_idx, real.columns.get_loc("split")] = "test"
real.iloc[val_idx, real.columns.get_loc("split")] = "val"

# a template group that ended up in val/test must not also be in train (other origins included)
held_groups = set(real.loc[real["split"] != "train", "group"])
leak = other["group"].isin(held_groups)
log(f"written / translated rows sharing a template with val or test: {leak.sum():,} -> dropped from train")
other = other[~leak]

train = pd.concat([real[real["split"] == "train"], other]).sample(frac=1, random_state=SEED)
val, test = real[real["split"] == "val"], real[real["split"] == "test"]

k = lambda f: set(f["text"].str.lower().str.replace(r"\s+", " ", regex=True).str.strip())
overlap = {"train-val": len(k(train) & k(val)), "train-test": len(k(train) & k(test)), "val-test": len(k(val) & k(test))}
groups = {"train-test": len(set(train["group"]) & set(test["group"])), "train-val": len(set(train["group"]) & set(val["group"]))}
log(f"same text in two splits: {overlap} | shared templates: {groups}")
assert sum(overlap.values()) == 0 and sum(groups.values()) == 0

OUT.mkdir(parents=True, exist_ok=True)
for name, f in (("train", train), ("val", val), ("test", test)):
    f[COLS].to_csv(OUT / f"{name}.csv", index=False)

allf = pd.concat([train.assign(split="train"), val.assign(split="val"), test.assign(split="test")])
log("\nrows per split and label:")
log(allf.groupby(["split", "label"]).size().unstack().fillna(0).astype(int).to_string())
log("\nrows per split, channel and label:")
log(allf.groupby(["split", "channel", "label"]).size().unstack().fillna(0).astype(int).to_string())
log("\ntrain by origin:")
log(train.groupby(["origin", "label"]).size().unstack().fillna(0).astype(int).to_string())
log("\ntest by source:")
log(test.groupby(["source", "label"]).size().unstack().fillna(0).astype(int).to_string())
(OUT / "split_report.txt").write_text("\n".join(lines) + "\n")
log(f"\nsaved -> {OUT}/")
