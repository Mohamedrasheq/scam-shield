"""
Compare models on the v2 test set (2,126 real messages, labels safe / spam / scam).

  gpt-6-luna  big model via the OpenAI API, zero-shot: the label rules as a prompt, no examples, no training
  v1.1.0      from results/run5/test_predictions.csv (made by the Colab notebook; download it from Drive)
  v2 (run5)   same file

  .venv/bin/python compare_models.py gpt      label the test set with gpt-6-luna (once; cached; resumes)
  .venv/bin/python compare_models.py table    the comparison table (+ results/compare/comparison.csv)

The big-model labels are cached in results/compare/gpt_test.jsonl, so the test set is sent only once.
"""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

sys.path.insert(0, "generation")
import api_writer                                              # noqa: E402  (load_env, client)

LABELS = ["safe", "spam", "scam"]
TEST, TRAIN = Path("data/splits_v2/test.csv"), Path("data/splits_v2/train.csv")
OUT = Path("results/compare")
GPT_CACHE = OUT / "gpt_test.jsonl"
RUN5 = Path("results/run5/test_predictions.csv")
BATCH = 50

GUIDE = Path("review/labeling_guide.md").read_text().split("## Scam families")[0]
SYSTEM = GUIDE + """
## This task

You get up to 50 messages as JSON lines: {"id": ..., "channel": ..., "text": ...}.
For each, decide ONE label: scam, spam or safe. "unclear" is NOT allowed here: if unsure, pick the most likely.
Reply with exactly one JSON line per message, same order, nothing else:
{"id": "...", "label": "scam"}
"""


def test_df():
    t = pd.read_csv(TEST, keep_default_na=False)
    t["id"] = [f"t{i:04d}" for i in range(len(t))]
    return t


# ------------------------------------------------------------------ big model
def gpt():
    api_writer.load_env()
    model = os.environ["OPENAI_MODEL"]
    OUT.mkdir(parents=True, exist_ok=True)
    t = test_df()
    have = {json.loads(l)["id"] for l in GPT_CACHE.read_text().splitlines()} if GPT_CACHE.exists() else set()
    todo = t[~t["id"].isin(have)]
    print(f"{len(todo)} of {len(t)} test messages to label with {model}")
    cl = api_writer.client()

    def one(b):
        user = "\n".join(json.dumps({"id": i, "channel": c, "text": x}, ensure_ascii=False)
                         for i, c, x in zip(b["id"], b["channel"], b["text"]))
        for _ in range(3):
            r = cl.chat.completions.create(model=model, messages=[{"role": "system", "content": SYSTEM},
                                                                  {"role": "user", "content": user}])
            got = {}
            for line in (r.choices[0].message.content or "").splitlines():
                try:
                    o = json.loads(line.strip().rstrip(","))
                except json.JSONDecodeError:
                    continue
                if o.get("id") in set(b["id"]) and str(o.get("label", "")).lower() in LABELS:
                    got[o["id"]] = str(o["label"]).lower()
            if len(got) == len(b):
                return got, r.usage
        return got, r.usage

    batches = [todo.iloc[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    tin = tout = 0
    with ThreadPoolExecutor(4) as pool:
        for got, u in pool.map(one, batches):
            with open(GPT_CACHE, "a") as f:
                f.writelines(json.dumps({"id": k, "label": v}) + "\n" for k, v in got.items())
            tin, tout = tin + u.prompt_tokens, tout + u.completion_tokens
            print(f"  +{len(got)} labels", flush=True)
    n = len(GPT_CACHE.read_text().splitlines())
    print(f"done: {n} of {len(t)} labelled | tokens this run: input {tin:,}, output {tout:,}")


# ------------------------------------------------------------------ scoring
def scores(name, truth, pred, note=""):
    truth, pred = np.asarray(truth), np.asarray(pred)
    is_scam_t, is_scam_p = truth == "scam", pred == "scam"
    return {"model": name,
            "accuracy (3 labels)": (truth == pred).mean() if set(pred) - {"scam", "not scam"} else np.nan,
            "macro-F1 (3 labels)": f1_score(truth, pred, labels=LABELS, average="macro") if set(pred) - {"scam", "not scam"} else np.nan,
            "scams caught": is_scam_p[is_scam_t].mean(),
            "safe flagged as scam": is_scam_p[truth == "safe"].mean(),
            "spam flagged as scam": is_scam_p[truth == "spam"].mean(),
            "runs on device": note}


def table():
    t = test_df()
    rows = []
    # big model
    if GPT_CACHE.exists():
        g = {json.loads(l)["id"]: json.loads(l)["label"] for l in GPT_CACHE.read_text().splitlines()}
        m = t["id"].isin(g)
        rows.append(scores(f"gpt-6-luna (zero-shot){'' if m.all() else f' [{m.sum()} of {len(t)}]'}",
                           t.loc[m, "label"], t.loc[m, "id"].map(g), "no, cloud API"))
    else:
        print("(no gpt-6-luna labels yet: run `compare_models.py gpt`)")
    # v1 and v2 from the notebook
    if RUN5.exists():
        r = pd.read_csv(RUN5, keep_default_na=False)
        same = lambda s: s.str.replace("\x00", "", regex=False).str.strip()   # Colab drops a stray null byte
        assert len(r) == len(t) and (same(r["text"]) == same(t["text"])).all(), "test_predictions.csv doesn't match the test set"
        rows.append(scores("v1.1.0 (scam / safe only)", r["label"], np.where(r["v1_p_scam"] > 0.5, "scam", "not scam"), "yes, 256 MB"))
        rows.append(scores("v2 (run5)", r["label"], r["pred"], "yes, 256 MB"))
    else:
        print(f"(no {RUN5}: run the Colab notebook, then download scam-shield-outputs/run5/test_predictions.csv there)")

    df = pd.DataFrame(rows)
    pct = lambda x: "-" if pd.isna(x) else (f"{x:.1%}" if isinstance(x, float) else x)
    shown = df.map(pct) if hasattr(df, "map") else df.applymap(pct)
    print(f"\nTest set: {len(t):,} real messages (safe {sum(t.label == 'safe')}, spam {sum(t.label == 'spam')}, "
          f"scam {sum(t.label == 'scam')}); SMS and email, no chat.\n")
    print(shown.to_string(index=False))
    OUT.mkdir(parents=True, exist_ok=True)
    shown.to_csv(OUT / "comparison.csv", index=False)
    print(f"\nsaved {OUT / "comparison.csv"}")


if __name__ == "__main__":
    {"gpt": gpt, "table": table}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: print(__doc__))()
