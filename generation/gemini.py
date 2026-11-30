"""
Helper for the Gemini part (Google AI Studio, by hand).

  .venv/bin/python generation/gemini.py next   copies the next Gemini prompt to the clipboard -> paste into AI Studio
  .venv/bin/python generation/gemini.py save   saves Gemini's reply (copy it first) into the right file, then checks it
"""

import csv
import subprocess
import sys
from pathlib import Path

PLAN, OUT, PROMPTS = Path("generation/plan.csv"), Path("generation/out"), Path("generation/gemini")
todo = [r["id"] for r in csv.DictReader(open(PLAN)) if r["writer"] == "gemini" and not (OUT / f"{r['id']}.jsonl").exists()]
if not todo:
    sys.exit("All Gemini assignments are done.")
aid = todo[0]

if sys.argv[1:] == ["next"]:
    subprocess.run(["pbcopy"], input=(PROMPTS / f"{aid}.txt").read_bytes(), check=True)
    print(f"Copied prompt for {aid} ({29 - len(todo) + 1} of 29). Paste it into AI Studio, copy the reply, then run: save")
elif sys.argv[1:] == ["save"]:
    reply = subprocess.run(["pbpaste"], capture_output=True, check=True).stdout.decode("utf-8")
    lines = [l for l in reply.splitlines() if l.strip().startswith("{")]
    if len(lines) < 40:
        sys.exit(f"The clipboard has only {len(lines)} message lines. Copy Gemini's whole reply, then run save again.")
    (OUT / f"{aid}.jsonl").write_text("\n".join(lines) + "\n")
    print(f"Saved {len(lines)} lines -> {OUT / (aid + '.jsonl')}")
    subprocess.run([sys.executable, "generation/check_generated.py"])
else:
    print(__doc__)
