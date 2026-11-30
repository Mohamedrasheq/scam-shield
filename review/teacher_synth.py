"""
Step 2e: label check of the synthetic safe and spam messages (data/processed/generated_v2.csv).

An OpenAI model (OPENAI_MODEL in .env) reads every synthetic safe / spam message WITHOUT its label and
labels it with review/labeling_guide.md. Messages are shuffled across types, 50 per request.
  - teacher agrees with the label        -> kept
  - teacher says another label / unclear -> removed (we don't train on doubtful labels)
Scam messages are not checked: a scam that reads calm and real is still a scam (a useful hard case).

  .venv/bin/python review/teacher_synth.py run       label everything not done yet (resumes after Ctrl+C)
  .venv/bin/python review/teacher_synth.py apply     write data/processed/generated_v2_checked.csv + report

Results: review/synth_results/batch_NNN.jsonl | token use: review/synth_usage.csv
"""

import csv
import hashlib
import json
import os
import random
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import api_writer                                              # noqa: E402  (load_env, client)
import gemini_batches as gb                                    # noqa: E402  (parse_messages)

SRC, OUT = Path("data/processed/generated_v2.csv"), Path("data/processed/generated_v2_checked.csv")
REPORT = Path("data/processed/generated_v2_checked_report.txt")
RES, USAGE = Path("review/synth_results"), Path("review/synth_usage.csv")
GUIDE = Path("review/labeling_guide.md")
BATCH, WORKERS, TRIES = 50, 4, 3
LABELS = {"scam", "spam", "safe", "unclear"}
lock = threading.Lock()

SYSTEM = GUIDE.read_text() + """

## This task

You get up to 50 messages as JSON lines: {"id": ..., "channel": ..., "text": ...}. There is NO current label:
judge each message fresh, from its text alone, as a careful person who receives it would.
Reply with exactly one JSON line per input message, in the same order, as the Output section shows.
Nothing else: no intro, no code fences.
"""


def load():
    df = pd.read_csv(SRC, keep_default_na=False)
    df["id"] = [hashlib.sha1(t.encode()).hexdigest()[:12] for t in df["text"]]
    return df


def batches(df):
    chk = df[df["label"].isin(["safe", "spam"])].sample(frac=1, random_state=7)     # mix types in every batch
    return [chk.iloc[i:i + BATCH] for i in range(0, len(chk), BATCH)]


def label_batch(cl, model, k, b):
    out = RES / f"batch_{k:03d}.jsonl"
    if out.exists():
        return "skip"
    ids = list(b["id"])
    user = "\n".join(json.dumps({"id": i, "channel": c, "text": t}, ensure_ascii=False)
                     for i, c, t in zip(b["id"], b["channel"], b["text"]))
    for attempt in range(1, TRIES + 1):
        r = cl.chat.completions.create(model=model, messages=[{"role": "system", "content": SYSTEM},
                                                              {"role": "user", "content": user}])
        with lock:
            new = not USAGE.exists()
            with open(USAGE, "a", newline="") as f:
                w = csv.writer(f)
                if new:
                    w.writerow(["time", "batch", "attempt", "input_tokens", "output_tokens"])
                w.writerow([datetime.now().isoformat(timespec="seconds"), k, attempt,
                            r.usage.prompt_tokens, r.usage.completion_tokens])
        got = {}
        dec = json.JSONDecoder(strict=False)
        for line in (r.choices[0].message.content or "").splitlines():
            line = line.strip().rstrip(",")
            if line.startswith("{"):
                try:
                    o = dec.decode(line)
                except json.JSONDecodeError:
                    continue
                if o.get("id") in ids and str(o.get("label", "")).lower() in LABELS:
                    got[o["id"]] = o
        if len(got) >= len(ids) - 2:                          # allow 1-2 missing rows; they count as unchecked
            out.write_text("\n".join(json.dumps(got[i], ensure_ascii=False) for i in ids if i in got) + "\n")
            return f"batch {k:03d}: {len(got)}/{len(ids)}"
    return f"batch {k:03d}: FAILED after {TRIES} tries ({len(got)}/{len(ids)} answers)"


def run():
    api_writer.load_env()
    model = os.environ["OPENAI_MODEL"]
    RES.mkdir(exist_ok=True)
    bs = batches(load())
    todo = [k for k in range(1, len(bs) + 1) if not (RES / f"batch_{k:03d}.jsonl").exists()]
    print(f"{len(bs)} batches of {BATCH} ({sum(len(b) for b in bs):,} safe + spam messages); {len(todo)} to do, "
          f"with {model}, {WORKERS} at a time. Ctrl+C to stop, rerun to continue.", flush=True)
    cl = api_writer.client()
    with ThreadPoolExecutor(WORKERS) as pool:
        futs = [pool.submit(label_batch, cl, model, k, bs[k - 1]) for k in todo]
        for f in as_completed(futs):
            try:
                print(" ", f.result(), flush=True)
            except Exception as e:
                print("  API error:", e, flush=True)
    done = len(list(RES.glob("batch_*.jsonl")))
    print(f"\n{done} of {len(bs)} batches done." + (" Run `apply` next." if done == len(bs) else " Rerun to finish."))


def apply():
    df = load()
    t = {}
    for f in sorted(RES.glob("batch_*.jsonl")):
        for line in f.read_text().splitlines():
            o = json.loads(line)
            t[o["id"]] = o
    df["teacher_label"] = df["id"].map(lambda i: str(t[i]["label"]).lower() if i in t else "")
    df["teacher_note"] = df["id"].map(lambda i: t[i].get("note", "") if i in t else "")
    checked = df["label"].isin(["safe", "spam"])
    missing = checked & (df["teacher_label"] == "")
    if missing.sum() > 0.01 * checked.sum():
        sys.exit(f"{missing.sum()} checked messages have no teacher answer: run `run` again first.")
    remove = checked & (df["teacher_label"] != "") & (df["teacher_label"] != df["label"])

    lines = [f"checked: {checked.sum():,} synthetic safe + spam messages (scam messages not checked)",
             f"removed: {remove.sum():,} ({remove.sum() / checked.sum():.1%}) where the teacher disagreed",
             f"no answer (kept): {missing.sum()}", ""]
    for lab in ("safe", "spam"):
        m = checked & (df["label"] == lab)
        r = remove & (df["label"] == lab)
        lines.append(f"{lab}: {r.sum():,} of {m.sum():,} removed ({r.sum() / m.sum():.1%}) -> teacher said "
                     + ", ".join(f"{k} {v}" for k, v in df.loc[r, "teacher_label"].value_counts().items()))
        for (ch, fam), g in df[r].groupby(["channel", "family"]):
            lines.append(f"    {ch:5s} {fam:28s} {len(g):4d} of {(m & (df['channel'] == ch) & (df['family'] == fam)).sum()}")
    lines.append("\nexamples of removed messages:")
    for _, row in df[remove].sample(min(25, remove.sum()), random_state=1).iterrows():
        lines.append(f"  [{row['label']} -> {row['teacher_label']}] ({row['teacher_note']}) "
                     + row["text"][:220].replace("\n", " / "))
    kept = df[~remove].drop(columns=["id", "teacher_label", "teacher_note"])
    kept.to_csv(OUT, index=False)
    lines.append(f"\nsaved: {len(kept):,} messages -> {OUT}")
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    {"run": run, "apply": apply}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
