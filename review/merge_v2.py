"""
Step 2c, part 3: merge the teacher's labels into the v2 dataset and finish cleaning.

Input : data/processed/clean_v2.csv + review/results/*.jsonl (all 75 batches, checked by check_results.py)
Output: data/processed/clean_v2_reviewed.csv + data/processed/clean_v2_reviewed_report.txt

Decisions (2026-11-22):
  1. Teacher label replaces the old one; 'unclear' rows are removed.
  2. A LOW-confidence answer that CHANGES the label: row removed (we don't train on guesses).
  3. Stock tips ("BUY X, target Rs 12"): spam, unless they ask for money, a paid group, or promise guaranteed returns.
Then:
  4. Email subjects: decode '=?UTF-8?B?...?=' into readable text.
  5. Tighter English check: drop rows with more common Spanish / Portuguese / Dutch / French / German words than English.
  6. Stronger duplicate removal: messages 85%+ similar within the same label (catches repeated templates like
     Rabobank card renewals or bailiff debts that differ only in names, amounts and links).

Run: .venv/bin/python review/merge_v2.py
"""

import hashlib
import json
import re
from collections import Counter
from email.header import decode_header, make_header
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

SRC = Path("data/processed/clean_v2.csv")
OUT = Path("data/processed/clean_v2_reviewed.csv")
REPORT = Path("data/processed/clean_v2_reviewed_report.txt")
NEAR_DUP = 0.85
lines = []


def log(msg):
    print(msg, flush=True)
    lines.append(msg)


def row_id(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


df = pd.read_csv(SRC, keep_default_na=False)
log(f"start: {len(df):,} rows | " + ", ".join(f"{k} {v:,}" for k, v in df["label"].value_counts().items()))

# ---------------------------------------------------------------- 1-2. teacher labels
answers = {}
for f in sorted(Path("review/results").glob("batch_*.jsonl")):
    for line in f.read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            answers[r["id"]] = r
df["id"] = df["text"].map(row_id)
a = df["id"].map(answers)
reviewed = a.notna()
log(f"teacher answers matched: {reviewed.sum():,} rows (of {len(answers):,} answers)")

t_label = a.map(lambda r: r["label"] if isinstance(r, dict) else "")
t_conf = a.map(lambda r: r.get("confidence", "") if isinstance(r, dict) else "")
t_fam = a.map(lambda r: r.get("family", "") if isinstance(r, dict) else "")
unclear = reviewed & (t_label == "unclear")
low_change = reviewed & ~unclear & (t_conf == "low") & (t_label != df["label"])
log(f"removed: {unclear.sum():,} unclear + {low_change.sum():,} low-confidence label changes")
df["teacher_label"], df["teacher_confidence"] = t_label, t_conf
df = df[~(unclear | low_change)].copy()
keep = df["teacher_label"] != ""
df.loc[keep, "label"] = df.loc[keep, "teacher_label"]
fam = t_fam[df.index]
df.loc[keep, "family"] = [f if l == "scam" else ("spam" if l == "spam" else "")
                          for f, l in zip(fam[keep], df.loc[keep, "label"])]
df.loc[(df["label"] == "safe") & (df["family"].isin(["unknown", "spam"])), "family"] = ""

# ---------------------------------------------------------------- 3. stock tips -> spam
tip = df["text"].str.contains(
    r"(?i)(?:\b(?:buy|sell)\b.{0,60}\b(?:target|tgt|sl|cmp|stop ?loss)\b)|upper circuit|multibagger", regex=True)
asks = df["text"].str.contains(
    r"(?i)\bpay\b|\bfee\b|\bfees\b|deposit|guarantee|assured|join .{0,30}(?:vip|paid|premium)|subscription charge",
    regex=True)
to_spam = tip & ~asks & (df["label"] == "scam")
df.loc[to_spam, ["label", "family"]] = ["spam", "spam"]
log(f"stock tips: {tip.sum():,} found, {to_spam.sum():,} moved scam -> spam "
    f"({(tip & asks).sum():,} kept as they ask for money / paid group / guaranteed returns)")

# ---------------------------------------------------------------- 4. decode email subjects
def decode_mime(t):
    if "=?" not in t:
        return t
    def one(m):
        try:
            return str(make_header(decode_header(m.group(0))))
        except Exception:
            return m.group(0)
    t = re.sub(r"=\?[\w-]+\?[BbQq]\?[^?\s]*\?=", one, t)
    return re.sub(r"\s+", " ", t).strip()


before = df["text"].str.contains(r"=\?[\w-]+\?[BbQq]\?", regex=True).sum()
df["text"] = df["text"].map(decode_mime)
after = df["text"].str.contains(r"=\?[\w-]+\?[BbQq]\?", regex=True).sum()
log(f"email subjects decoded: {before - after:,} rows ({after:,} left encoded)")

# ---------------------------------------------------------------- 5. tighter English check
EN = set("the to you your a is for and of on in we has been please this be are with have now an it will our at "
         "as by if from or not can verify account click here".split())
OTHER = set("de la que el en los las para por con una del se su al es lo como mas pero sus le esta "
            "não você seu sua com uma pelo pela das dos ao foi "
            "het een van en ik je dat niet op zijn te voor met uw om "
            "les des est pas vous une dans pour sur avec votre "
            "und der die das ist nicht sie mit ihr ihre auf für".split())
words = df["text"].str.lower().str.findall(r"[a-zà-ÿ']+")
en_n = words.map(lambda w: sum(x in EN for x in w))
ot_n = words.map(lambda w: sum(x in OTHER and x not in EN for x in w))
foreign = ot_n > en_n
log(f"not English (more foreign than English common words): {foreign.sum():,} removed, e.g. "
    f"{df.loc[foreign, 'text'].str[:60].head(3).tolist()}")
df = df[~foreign]

# ---------------------------------------------------------------- 6. stronger duplicate removal
df = df.reset_index(drop=True)
key = (df["text"].str.lower().str.replace(r"<[a-z_]+>", " ", regex=True)
       .str.replace(r"\b[a-z0-9-]+(\.[a-z0-9-]+)+\b", " ", regex=True)
       .str.replace(r"\d+", "#", regex=True).str.replace(r"[^a-z#]+", " ", regex=True).str.strip().str[:600])
vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2).fit_transform(key)
dist, idx = NearestNeighbors(n_neighbors=50, metric="cosine", algorithm="brute", n_jobs=-1).fit(vec).kneighbors(vec)
labels = df["label"].tolist()
real_first = df["origin"].map({"real": 0, "translated": 1, "written": 2}).tolist()
order = sorted(range(len(df)), key=lambda i: (real_first[i], i))       # keep real rows over written copies
rank = {i: k for k, i in enumerate(order)}
kept = [True] * len(df)
for i in order:
    for d, j in zip(dist[i], idx[i]):
        if j != i and rank[j] < rank[i] and kept[j] and 1 - d >= NEAR_DUP and labels[j] == labels[i]:
            kept[i] = False
            break
log(f"near-duplicates ({NEAR_DUP:.0%}+ similar, same label): {kept.count(False):,} removed")
df = df[kept]

# ---------------------------------------------------------------- report + save
df = df.drop(columns=["id", "needs_review"])
log(f"\nfinal: {len(df):,} rows")
log("labels: " + ", ".join(f"{k} {v:,} ({v / len(df):.0%})" for k, v in df["label"].value_counts().items()))
log("channels: " + ", ".join(f"{k} {v:,}" for k, v in df["channel"].value_counts().items()))
log("origin: " + ", ".join(f"{k} {v:,}" for k, v in df["origin"].value_counts().items()))
for ch in ("sms", "email", "chat"):
    sub = df[df["channel"] == ch]
    log(f"  {ch:5s}: " + ", ".join(f"{k} {v:,}" for k, v in sub["label"].value_counts().items()))
log("scam families: " + ", ".join(f"{k} {v:,}" for k, v in
                                   df.loc[df["label"] == "scam", "family"].value_counts().items()))
log("safe types (top): " + ", ".join(f"{k or '-'} {v:,}" for k, v in
                                      df.loc[df["label"] == "safe", "family"].value_counts().head(12).items()))
df.to_csv(OUT, index=False)
REPORT.write_text("\n".join(lines) + "\n")
log(f"saved -> {OUT}")
