"""
Step 2d, part 3: check the written messages (Claude and Gemini) and, with --build, collect them.

For every assignment in generation/plan.csv, reads generation/out/<id>.jsonl and checks:
  - the file exists and is valid JSONL; at least 45 of the 50 messages
  - label / family / channel match the assignment; text is English and the right length for the channel
  - no near-copies inside the file (85%+ similar)
Prints progress per writer, then problems.

--build: writes data/processed/generated_v2.csv with every valid message (columns: text, label, family,
channel, origin=written, source=claude|gemini), removing near-copies across files and against the dataset.

Run: .venv/bin/python generation/check_generated.py [--build]
"""

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

OUT = Path("generation/out")
LIMITS = {"sms": (20, 480), "chat": (10, 1200), "email": (150, 3500)}
EN = set("the to you your a is for and of on in we has been please this be are with have now an it will our at "
         "as by if from or not can i me my".split())


def english(t, channel=""):
    """Receipts and statements are mostly items and numbers: a lower bar for emails, but still English."""
    w = re.findall(r"[a-z']+", t.lower())
    bar = 0.04 if channel == "email" else 0.08
    return len(w) >= 3 and sum(x in EN for x in w) / len(w) >= bar


def near_dups(texts, threshold=0.85, against=None):
    """Indexes of texts that are 85%+ similar to an earlier text (or to any text in `against`)."""
    base = list(against or [])
    allt = base + list(texts)
    key = [re.sub(r"\d+", "#", t.lower())[:600] for t in allt]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1).fit_transform(key)
    k = min(20, len(allt))
    dist, idx = NearestNeighbors(n_neighbors=k, metric="cosine", algorithm="brute").fit(vec).kneighbors(vec)
    nb, bad = len(base), set()
    for i in range(nb, len(allt)):
        for d, j in zip(dist[i], idx[i]):
            if j != i and (j < nb or (j < i and j - nb not in bad)) and 1 - d >= threshold:
                bad.add(i - nb)
                break
    return bad


plan = list(csv.DictReader(open("generation/plan.csv")))
good, problems, todo = [], [], Counter()
done = Counter()
for a in plan:
    f = OUT / f"{a['id']}.jsonl"
    if not f.exists():
        todo[a["writer"]] += 1
        continue
    rows, bad_lines = [], 0
    for line in f.read_text().splitlines():
        line = line.strip().strip(",")
        if not line or line.startswith("```"):
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            bad_lines += 1
    lo, hi = LIMITS[a["channel"]]
    ok = [r for r in rows if isinstance(r, dict) and r.get("label") == a["label"] and r.get("family") == a["family"]
          and r.get("channel") == a["channel"] and isinstance(r.get("text"), str)
          and lo <= len(r["text"]) <= hi and english(r["text"], a["channel"])]
    dup = near_dups([r["text"] for r in ok])
    ok = [r for k, r in enumerate(ok) if k not in dup]
    issues = []
    if bad_lines:
        issues.append(f"{bad_lines} lines not valid JSON")
    if not int(a["n"]) - 10 <= len(rows) - bad_lines <= int(a["n"]) + 2:         # 40-52 is fine (incomplete ones dropped)
        issues.append(f"{len(rows)} messages (asked {a['n']}, 40-52 is fine)")
    if len(ok) < 38:
        issues.append(f"only {len(ok)} usable (wrong label/family/channel, length or language: "
                      f"{len(rows) - len(ok) - len(dup)}, near-copies: {len(dup)})")
    if issues:
        problems.append(f"{a['id']} ({a['writer']}): " + "; ".join(issues))
    else:
        done[a["writer"]] += 1
    good += [dict(r, source=a["writer"]) for r in ok]

for w in ("claude", "gemini"):
    total = sum(a["writer"] == w for a in plan)
    nxt = next((a["id"] for a in plan if a["writer"] == w and not (OUT / f"{a['id']}.jsonl").exists()), "-")
    print(f"{w:6s}: {done[w]} of {total} assignments complete and valid | still to do: {todo[w]} (next: {nxt})")
for p in problems[:25]:
    print("  PROBLEM:", p)

if "--build" in sys.argv:
    if todo.total() or problems:
        sys.exit("Not built: finish and fix every assignment first.")
    df = pd.DataFrame(good)
    existing = pd.concat([pd.read_csv(p, keep_default_na=False)["text"] for p in (
        "data/processed/clean_v2_reviewed.csv", "data/processed/enron_safe_v2.csv",
        "data/processed/enron_spam_reviewed_v2.csv")]).tolist()
    cross = near_dups(df["text"].tolist(), against=existing)
    df = df.drop(index=list(cross)).reset_index(drop=True)
    # same template with names / brands / numbers swapped: keep one per template, per message type
    sys.path.insert(0, "generation")
    from sameness import keep_distinct
    keep = []
    for _, g in df.groupby(["channel", "label", "family"], sort=False):
        keep += [g.index[k] for k in keep_distinct(g["text"].tolist())]
    print(f"template twins removed: {len(df) - len(keep):,}")
    df = df.loc[sorted(keep)].reset_index(drop=True)
    df["origin"] = "written"
    df = df[["text", "label", "family", "channel", "origin", "source"]]
    df.to_csv("data/processed/generated_v2.csv", index=False)
    print(f"\nbuilt: {len(df):,} messages ({len(cross):,} near-copies of other files / the dataset removed)")
    print(df.groupby(["channel", "label"]).size().to_string())
