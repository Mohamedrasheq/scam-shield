"""
Step 2d, automatic: an OpenAI model writes the remaining assignments, part by part, with the same cards,
rules and checks as the Gemini helper (generation/gemini_batches.py). No copy-paste.

Setup (once): create scam-detector/.env (ignored by git) with
    OPENAI_API_KEY=sk-...
    OPENAI_MODEL=<a model id from the `models` list>

  .venv/bin/python generation/api_writer.py models            list the models your key can use
  .venv/bin/python generation/api_writer.py run --limit 1     write 1 assignment (test run)
  .venv/bin/python generation/api_writer.py run --limit 50    write up to 50 assignments
  .venv/bin/python generation/api_writer.py run --all         write everything left

Each part: send the cards -> check the reply (complete, right fields, not samey) -> save.
A failed check is sent back once or twice with the fix request; after that the assignment is skipped and
listed in generation/api_skipped.csv. Token use is logged in generation/api_usage.csv.
Stop any time with Ctrl+C: finished parts are saved, a rerun continues where it stopped.
"""

import argparse
import csv
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gemini_batches as gb                                   # noqa: E402

ENV = Path(".env")
USAGE, SKIPPED = Path("generation/api_usage.csv"), Path("generation/api_skipped.csv")
MAX_TRIES = 3
lock = threading.Lock()


def load_env():
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("No OPENAI_API_KEY. Put it in scam-detector/.env as: OPENAI_API_KEY=sk-...")


def client():
    from openai import OpenAI
    return OpenAI(timeout=600)


def system_prompt(aid, part):
    return gb.full_prompt(aid, part).split("## First part")[0].replace(
        "I'll send you one part at a time", "Each request is one part")


def log(path, row):
    with lock:
        new = not path.exists()
        with open(path, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(row))
            if new:
                w.writeheader()
            w.writerow(row)


def write_part(cl, model, aid, part):
    """Ask for one part, retrying with the fix request. Returns (ok, message)."""
    msgs = [{"role": "system", "content": system_prompt(aid, part)},
            {"role": "user", "content": gb.part_message(aid, part)}]
    for attempt in range(1, MAX_TRIES + 1):
        t0 = time.time()
        r = cl.chat.completions.create(model=model, messages=msgs)
        reply = r.choices[0].message.content or ""
        u = r.usage
        log(USAGE, {"time": datetime.now().isoformat(timespec="seconds"), "model": model, "id": aid, "part": part,
                    "attempt": attempt, "input_tokens": u.prompt_tokens, "output_tokens": u.completion_tokens,
                    "seconds": round(time.time() - t0)})
        with lock:                                            # saving touches shared files
            ok, info, fix = gb.check_and_save(aid, part, reply, writer="openai")
        if ok:
            return True, info
        if not fix:
            return False, info
        msgs += [{"role": "assistant", "content": reply}, {"role": "user", "content": fix}]
    return False, f"{info} (after {MAX_TRIES} tries)"


def write_assignment(cl, model, aid):
    for part in (1, 2):
        if gb.done(aid):
            break
        if part == 1 and gb.part_file(aid, 1).exists():
            continue                                          # part 1 already saved (e.g. by hand)
        ok, info = write_part(cl, model, aid, part)
        print(f"  {info}", flush=True)
        if not ok:
            log(SKIPPED, {"time": datetime.now().isoformat(timespec="seconds"), "id": aid, "part": part, "why": info})
            return False
    return True


def run(args):
    load_env()
    model = args.model or os.environ.get("OPENAI_MODEL")
    if not model:
        sys.exit("No model set. Run `models`, then add OPENAI_MODEL=<id> to .env (or pass --model).")
    todo = [aid for _, ids in gb.chats() for aid in ids if not gb.done(aid)]
    if not args.all:
        todo = todo[:args.limit]
    print(f"Writing {len(todo)} assignment(s) with {model}, {args.workers} at a time. Ctrl+C to stop.", flush=True)
    cl, ok = client(), 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(write_assignment, cl, model, aid): aid for aid in todo}
        for f in as_completed(futures):
            try:
                ok += f.result()
            except Exception as e:                            # API error: log it, keep going
                print(f"  {futures[f]}: API error: {e}", flush=True)
                log(SKIPPED, {"time": datetime.now().isoformat(timespec="seconds"), "id": futures[f], "part": "?",
                              "why": f"API error: {e}"[:300]})
    print(f"\nDone: {ok} of {len(todo)} assignments written.")
    if USAGE.exists():
        rows = list(csv.DictReader(open(USAGE)))
        print(f"Tokens so far (all runs): input {sum(int(r['input_tokens']) for r in rows):,} | "
              f"output {sum(int(r['output_tokens']) for r in rows):,}")


def models(_):
    load_env()
    ids = sorted(m.id for m in client().models.list())
    print("\n".join(i for i in ids if i.startswith(("gpt", "o"))))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("models")
    r = sub.add_parser("run")
    r.add_argument("--limit", type=int, default=1)
    r.add_argument("--all", action="store_true")
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--model")
    a = p.parse_args()
    {"models": models, "run": run}[a.cmd](a)
