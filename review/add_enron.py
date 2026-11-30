"""
Step 2d, part 1: real emails from Enron-Spam (Metsis et al., 2006; Enron mail made public by the US regulator).

  ham  -> ~2,500 real work emails, label safe (family work_email). No review needed: written by employees.
  spam -> ~1,500 spam emails sent to Enron staff. They mix plain spam (pharmacy, stocks, software) with scams
          (419, phishing), so they go to the AI teacher as new batches (076 onward), same process as step 2c.

Cleaning: re-join split punctuation ("don ' t" -> "don't"), drop automated system logs, mask like v2
(phones / emails / long numbers masked, link domains kept), drop 85%+ similar copies.

Writes data/processed/enron_safe_v2.csv, data/processed/enron_spam_candidates_v2.csv,
       review/batches/batch_076.csv ...
Run: .venv/bin/python review/add_enron.py
"""

import hashlib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # project root: text_utils.py

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

from text_utils import prepare_v2

SRC = Path("data/candidates/enron_spam/enron_spam_data.csv")
N_SAFE, N_SPAM, BATCH, FIRST_BATCH = 2500, 1500, 200, 76


def detok(t):
    t = re.sub(r"\s+([.,!?;:%)\]])", r"\1", t)
    t = re.sub(r"([(\[$])\s+", r"\1", t)
    t = re.sub(r"\s*'\s*(s|t|re|ve|m|ll|d)\b", r"'\1", t)
    t = re.sub(r"(?:\s*-\s*){2,}", " -- ", t)
    t = re.sub(r"(\w)\s*/\s*(\w)", r"\1/\2", t)
    t = re.sub(r"\s*@\s*", "@", t)
    # Enron's own name and mail routing appear in most emails: remove them so "enron" can't become a "safe" clue
    t = re.sub(r"\S*/(?:hou|na|corp|enron|ect|ees|lon)/\S*|\S+@ect\b|@enron\b", " ", t, flags=re.I)
    t = re.sub(r"(?i)\benron(?:\s+(?:north america|corp\.?|communications|online))?\b", "the company", t)
    return re.sub(r"\s+", " ", t).strip()


def row_id(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def dedupe(texts, threshold=0.85):
    key = texts.str.lower().str.replace(r"\d+", "#", regex=True).str[:600]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2).fit_transform(key)
    dist, idx = NearestNeighbors(n_neighbors=20, metric="cosine", algorithm="brute", n_jobs=-1).fit(vec).kneighbors(vec)
    keep = [True] * len(texts)
    for i in range(len(texts)):
        if any(j < i and keep[j] and 1 - d >= threshold for d, j in zip(dist[i], idx[i])):
            keep[i] = False
    return texts[keep]


df = pd.read_csv(SRC, keep_default_na=False)
df["text"] = (df["Subject"].astype(str) + "\n" + df["Message"].astype(str)).map(detok)
df = df[(df["text"].str.len() > 120) & (df["text"].str.len() < 4000)]
logs = df["text"].str.contains(r"(?i)hourahead|start date: \d|parsing file|no ancillary schedules|"
                               r"variances detected|imceanotes|^\s*\S+\s*$", regex=True)
df = df[~logs]
df["text"] = df["text"].map(prepare_v2)
print(f"Enron-Spam after cleaning: {len(df):,} ({df['Spam/Ham'].value_counts().to_dict()}), "
      f"{logs.sum():,} system logs dropped")

ham = dedupe(df.loc[df["Spam/Ham"] == "ham", "text"].reset_index(drop=True))
ham = ham.sample(min(N_SAFE, len(ham)), random_state=1)
safe = pd.DataFrame({"text": ham.values, "label": "safe", "family": "work_email", "channel": "email",
                     "origin": "real", "source": "enron"})
safe.to_csv("data/processed/enron_safe_v2.csv", index=False)
print(f"safe work emails: {len(safe):,} -> data/processed/enron_safe_v2.csv")

sp = dedupe(df.loc[df["Spam/Ham"] == "spam", "text"].reset_index(drop=True))
sp = sp.sample(min(N_SPAM, len(sp)), random_state=1)
cand = pd.DataFrame({"text": sp.values, "label": "spam", "family": "spam", "channel": "email",
                     "origin": "real", "source": "enron"})
cand.to_csv("data/processed/enron_spam_candidates_v2.csv", index=False)
cand["id"] = cand["text"].map(row_id)
cand = cand.rename(columns={"label": "current_label", "family": "current_family"})
cand["text"] = cand["text"].str.slice(0, 1500)
out = Path("review/batches")
for old in out.glob("batch_*.csv"):
    if int(old.stem.split("_")[1]) >= FIRST_BATCH:
        old.unlink()
n = FIRST_BATCH
for start in range(0, len(cand), BATCH):
    cand.iloc[start:start + BATCH][["id", "text", "current_label", "current_family", "channel", "origin"]] \
        .to_csv(out / f"batch_{n:03d}.csv", index=False)
    n += 1
print(f"spam emails for the teacher: {len(cand):,} -> batches {FIRST_BATCH:03d}-{n - 1:03d}")
