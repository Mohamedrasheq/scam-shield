"""
Step 2c, part 2: check the teacher's results, then (with --apply) merge them into the dataset.

Checks every batch in review/batches/ against review/results/:
  - a result file exists, every input id answered exactly once, no extra ids
  - label is scam / spam / safe / unclear; scam rows have a valid family
Then reports how many labels changed, and shows examples.

--apply writes data/processed/clean_v2_reviewed.csv:
  - labels and families replaced by the teacher's answer
  - 'unclear' rows removed
  - columns teacher_label, teacher_confidence, teacher_note kept for later checks

Run: .venv/bin/python review/check_results.py [--apply]
"""

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

BATCHES, RESULTS = Path("review/batches"), Path("review/results")
LABELS = {"scam", "spam", "safe", "unclear"}
FAMILIES = {"bank_account", "login_alert", "otp_theft", "delivery", "government_tax", "police_legal", "toll_fine",
            "utility_telecom", "subscription", "prize_lottery", "job_task", "investment_crypto",
            "romance_wrong_number", "family_impersonation", "business_email", "tech_support",
            "marketplace_shopping", "loan_debt", "charity_health", "advance_fee_refund", "other"}


def row_id(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


if __name__ == "__main__":
    answers, problems, done, missing = {}, [], 0, []
    for b in sorted(BATCHES.glob("batch_*.csv")):
        want = pd.read_csv(b, keep_default_na=False)["id"].tolist()
        res = RESULTS / (b.stem + ".jsonl")
        if not res.exists():
            missing.append(b.stem)
            continue
        got = []
        for k, line in enumerate(res.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                problems.append(f"{res.name}:{k} not valid JSON")
                continue
            got.append(r.get("id"))
            if r.get("label") not in LABELS:
                problems.append(f"{res.name}:{k} bad label {r.get('label')!r}")
            elif r["label"] == "scam" and r.get("family") not in FAMILIES:
                problems.append(f"{res.name}:{k} bad family {r.get('family')!r}")
            else:
                answers[r["id"]] = r
        if Counter(got) != Counter(want):
            extra, lost = set(got) - set(want), set(want) - set(got)
            dup = [i for i, c in Counter(got).items() if c > 1]
            problems.append(f"{res.name}: {len(lost)} ids missing, {len(extra)} unknown, {len(dup)} repeated")
        else:
            done += 1

    total = len(list(BATCHES.glob("batch_*.csv")))
    print(f"batches complete and valid: {done} of {total} | still to do: {len(missing)}"
          + (f" (next: {missing[0]})" if missing else ""))
    for p in problems[:20]:
        print("  PROBLEM:", p)
    if not answers:
        sys.exit()

    df = pd.read_csv("data/processed/clean_v2.csv", keep_default_na=False)
    df["id"] = df["text"].map(row_id)
    seen = df[df["id"].isin(answers)]
    new = seen["id"].map(lambda i: answers[i]["label"])
    print(f"\nanswered rows: {len(seen):,}")
    print("teacher labels:", dict(Counter(new)))
    changes = Counter(zip(seen["label"], new))
    print("current -> teacher:", {f"{a}->{b}": c for (a, b), c in changes.most_common() if a != b})
    low = sum(answers[i].get("confidence") == "low" for i in seen["id"])
    print(f"low confidence: {low:,}")
    fam = Counter(answers[i].get("family") for i in seen["id"] if answers[i]["label"] == "scam")
    print("families for scam:", dict(fam.most_common()))
    flips = seen[seen["label"] != new].head(8)
    for _, r in flips.iterrows():
        a = answers[r["id"]]
        print(f"  [{r['label']} -> {a['label']}] {r['text'][:110]!r}  ({a.get('note', '')})")

    if "--apply" in sys.argv:
        if missing or problems:
            sys.exit("Not applied: finish and fix every batch first.")
        a = df["id"].map(answers)
        has = a.notna()
        df["teacher_label"] = a.map(lambda r: r["label"] if isinstance(r, dict) else "")
        df["teacher_confidence"] = a.map(lambda r: r.get("confidence", "") if isinstance(r, dict) else "")
        df["teacher_note"] = a.map(lambda r: r.get("note", "") if isinstance(r, dict) else "")
        df.loc[has, "label"] = df.loc[has, "teacher_label"]
        df.loc[has, "family"] = a[has].map(lambda r: r.get("family", "") if r["label"] == "scam"
                                           else ("spam" if r["label"] == "spam" else ""))
        n = len(df)
        df = df[df["label"] != "unclear"].drop(columns=["id"])
        out = Path("data/processed/clean_v2_reviewed.csv")
        df.to_csv(out, index=False)
        print(f"\napplied: removed {n - len(df):,} unclear rows -> {len(df):,} rows in {out}")
