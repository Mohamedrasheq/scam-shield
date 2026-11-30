"""
Step 2d: Gemini (Google AI Studio) writes every unwritten assignment in plan.csv, guided by message cards.

How it works
  - Every assignment is written in 2 parts of 25 messages. Each part comes with 25 cards (generation/cards.py):
    one card per message, fixing situation, country, tone, length, layout, link style and date.
  - 1 AI Studio chat = 5 assignments = 10 parts (~250 messages). Then a new chat (long chats get lazy and samey).
  - After each reply, `add` checks it and puts the NEXT message for Gemini on your clipboard. Just paste it.

  .venv/bin/python generation/gemini_batches.py make      once: plan the chats (generation/gemini_batches/chats.csv)
  .venv/bin/python generation/gemini_batches.py next      copy the message for the current part (start or resume)
  .venv/bin/python generation/gemini_batches.py restart   copy a full new-chat prompt starting at the current part
  .venv/bin/python generation/gemini_batches.py add       save Gemini's reply (Copy markdown first), check it
  .venv/bin/python generation/gemini_batches.py status    progress per chat
"""

import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cards import cards                                     # noqa: E402
from sameness import MAX_SAMEY, samey                      # noqa: E402

PLAN, OUT, DIR = Path("generation/plan.csv"), Path("generation/out"), Path("generation/gemini_batches")
GUIDE = Path("generation/writing_guide.md")
PARTS = DIR / "parts"
PER_PART, PER_CHAT = 25, 5
DATE_LINE = re.compile(r"^(Subject:[^\n]*\n)\s*Date:[^\n]*\n", re.I)
MIN_LEN = {"email": 150, "chat": 10, "sms": 20}

RULES = """
## Cards (very important)

Every message comes with a **card**: situation | country | tone | length | layout | link style | date
(and sometimes HARD CASE). Write **one message per card, in card order**, and follow every part of it:

- **Situation and country:** pick a real company, person or service that fits, from that country, with local
  currency, names and phone formats. Use a different sender for every message; don't reuse senders from
  earlier replies in this chat.
- **Tone, length, layout:** follow them exactly. Length: short = 1-2 sentences (email: 40-70 words),
  medium = email 80-150 words, long = email 150-250 words (sms stays under 300 characters, chat under 6 lines).
- **Link style:** follow it. Write real-looking links (no placeholders).
- **Date:** use dates near the card's date. Invent fresh order numbers, amounts and ids every time;
  never reuse a number.
- **No shared template:** no two messages may share the same opening, the same structure or the same
  closing lines. If two cards look alike, make the messages look clearly different anyway.
- Never write placeholders like <URL>, [Name], XXXX or {amount}. No AI clichés ("I hope this finds you
  well", "rest assured", "seamless", "valued customer").
- **Who writes:** every message is written BY the sender (company, person, group) TO the reader. Never write
  the reader's own reply or thoughts.
- **Safe means safe:** a safe message never asks the reader to click a link to log in, verify, update payment
  or confirm details. It tells them to open the official app or go to the official site themselves.
  Scam messages are the ones that push links, codes, payments or calls.
- **Every message complete:** every email has a `Subject:` line and a full body. Never a subject alone.

## How we work in this chat

I'll send you one part at a time: a header line `### <id> part <n>`, the assignment, and 25 cards.
Reply with the same header line, then exactly 25 JSONL lines (one per card), nothing else: no intro, no notes,
no code fences. Then stop and wait for my next part.
"""


# ------------------------------------------------------------------ plan
def plan():
    return {a["id"]: a for a in csv.DictReader(open(PLAN))}


def done(aid):
    return (OUT / f"{aid}.jsonl").exists()


def part_file(aid, part):
    return PARTS / f"{aid}.p{part}.jsonl"


def chats():
    """[(chat_no, [assignment ids])]"""
    out = {}
    for r in csv.DictReader(open(DIR / "chats.csv")):
        out.setdefault(int(r["chat"]), []).append(r["id"])
    return sorted(out.items())


def make():
    p = plan()
    todo = [aid for aid in p if not done(aid)]
    for aid in todo:
        p[aid]["writer"] = "gemini"
    with open(PLAN, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(next(iter(p.values()))))
        w.writeheader()
        w.writerows(p.values())
    DIR.mkdir(exist_ok=True)
    PARTS.mkdir(exist_ok=True)
    with open(DIR / "chats.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["chat", "id"])
        for k, aid in enumerate(todo):
            w.writerow([k // PER_CHAT + 1, aid])
    for old in DIR.glob("batch_*.txt"):                       # prompts of the old (no-card) flow
        old.unlink()
    (DIR / "batches.csv").unlink(missing_ok=True)
    n = (len(todo) + PER_CHAT - 1) // PER_CHAT
    print(f"{len(todo)} assignments ({len(todo) * 50:,} messages) -> {n} chats of {PER_CHAT} assignments")


# ------------------------------------------------------------------ where are we
def current():
    """(chat_no, assignment id, part) of the first unfinished part, or None."""
    for c, ids in chats():
        for aid in ids:
            if done(aid):
                continue
            return c, aid, (2 if part_file(aid, 1).exists() else 1)
    return None


def first_unit_of_chat(c, aid, part):
    ids = dict(chats())[c]
    return part == 1 and all(done(i) for i in ids[:ids.index(aid)])


def part_message(aid, part):
    a = plan()[aid]
    return (f"### {aid} part {part}\n\n"
            f"channel: {a['channel']} | label: {a['label']} | family: {a['family']}\n"
            f"what: {a['brief']}\n" + (f"{a['extra']}\n" if a["extra"] else "")
            + f"\nJSON fields for every line: \"label\": \"{a['label']}\", \"family\": \"{a['family']}\", "
              f"\"channel\": \"{a['channel']}\"\n\nCards:\n" + "\n".join(cards(a, part, PER_PART)) + "\n")


def full_prompt(aid, part):
    guide = GUIDE.read_text().split("## Output format")
    out_fmt = guide[1].replace("- Write exactly the number of messages the assignment asks for.\n", "")
    return guide[0] + RULES + "\n## Output format" + out_fmt + "\n## First part\n\n" + part_message(aid, part)


def copy(text):
    subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)


def copy_current(force_full=False):
    cur = current()
    if not cur:
        sys.exit("All parts are done. Tell Claude, then run: .venv/bin/python generation/check_generated.py --build")
    c, aid, part = cur
    if force_full or first_unit_of_chat(c, aid, part):
        copy(full_prompt(aid, part))
        print(f"Copied the NEW-CHAT prompt (chat {c}, {aid} part {part}).")
        print("Open a NEW chat in AI Studio, paste, run. Then: Copy markdown on the reply -> run add.")
    else:
        copy(part_message(aid, part))
        print(f"Copied the message for {aid} part {part} (chat {c}). Paste it into the SAME AI Studio chat.")


# ------------------------------------------------------------------ add a reply
def parse_messages(reply):
    """Every JSON object with a "text" field, even when a message has real line breaks inside."""
    dec, out, i = json.JSONDecoder(strict=False), [], 0
    while (i := reply.find("{", i)) != -1:
        try:
            obj, end = dec.raw_decode(reply, i)
        except json.JSONDecodeError:
            i += 1
            continue
        if isinstance(obj, dict) and isinstance(obj.get("text"), str):
            out.append(obj)
        i = end
    return out


def check_and_save(aid, part, reply, writer=None):
    """Check one reply for (aid, part) and save it. Returns (ok, message, fix_request_or_None).
    Shared by `add` (Gemini, by hand) and api_writer.py (automatic)."""
    a = plan()[aid]
    msgs = parse_messages(reply)
    # only a different LABEL matters (e.g. the writer itself calls a "safe" card a scam); a missing or odd
    # family / channel field is a format slip: those fields are set from the assignment when saving
    bad_fields = [x for x in msgs if str(x.get("label", a["label"])).strip().lower() != a["label"]]
    short = [x for x in msgs if len(x["text"]) < MIN_LEN[a["channel"]]]
    msgs = [x for x in msgs if x not in short and x not in bad_fields]
    for x in msgs:                                            # a "Date:" line under the subject is a card artefact
        x["text"] = DATE_LINE.sub(r"\1", x["text"])

    if len(msgs) < 20:
        return (False, f"Not saved: only {len(msgs)} usable messages ({len(short)} cut short, "
                       f"{len(bad_fields)} with wrong fields).",
                f"Your reply has only {len(msgs)} complete messages. Rewrite {aid} part {part} in full: one complete "
                f"message per card, 25 lines, starting with ### {aid} part {part}")
    texts = [x["text"] for x in msgs]
    earlier = [json.loads(l)["text"] for l in part_file(aid, 1).read_text().splitlines()] if part == 2 else []
    if set(texts) & set(earlier):
        return (False, "Not saved: this is part 1 again (already saved). Copy the NEWEST reply (part 2). "
                       "If part 2 isn't written yet, run `next` and paste that into the same chat.", None)
    share, _ = samey(earlier + texts)
    if share > MAX_SAMEY:
        return (False, f"Not saved: too samey ({share:.0%} of messages share a template; real messages: 0-30%).",
                f"These messages are too similar: same structure, openings and closing lines with names swapped. "
                f"Rewrite {aid} part {part}: follow each card's layout, tone and length exactly, and give every "
                f"message a different structure, opening and ending. Start with ### {aid} part {part}")

    lines = [json.dumps({"text": x["text"], "label": a["label"], "family": a["family"], "channel": a["channel"]},
                        ensure_ascii=False) for x in msgs]
    dropped = len(short) + len(bad_fields)
    note = f" (dropped {dropped} incomplete)" if dropped else ""
    if part == 1:
        part_file(aid, 1).write_text("\n".join(lines) + "\n")
        return True, f"Saved {aid} part 1: {len(lines)} messages{note}, {share:.0%} samey.", None
    all_lines = part_file(aid, 1).read_text().splitlines() + lines
    (OUT / f"{aid}.jsonl").write_text("\n".join(all_lines) + "\n")
    part_file(aid, 1).unlink()
    if writer:
        set_writer(aid, writer)
    return True, f"Saved {aid}: {len(all_lines)} messages{note}, {share:.0%} samey. Assignment done.", None


def set_writer(aid, writer):
    p = plan()
    p[aid]["writer"] = writer
    with open(PLAN, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(next(iter(p.values()))))
        w.writeheader()
        w.writerows(p.values())


def add():
    cur = current()
    if not cur:
        sys.exit("All parts are done already.")
    c, aid, part = cur
    reply = subprocess.run(["pbpaste"], capture_output=True, check=True).stdout.decode("utf-8")
    if not reply.strip():
        sys.exit("The clipboard is empty (copying a screenshot replaces it). "
                 "Use Copy markdown on Gemini's reply again, then run add.")
    m = re.search(r"^[#*\s]*`?([a-z]+_[a-z0-9_]+)`?[\s*-]*(?:part\s*(\d))?", reply, re.M | re.I)
    if m and "{" not in m.group(0):
        got_id, got_part = m.group(1), int(m.group(2) or part)
    elif '"text"' in reply:                                  # no header line: assume the current part
        got_id, got_part = aid, part
        print(f"(No header line in the reply; treating it as {aid} part {part}.)")
    else:
        sys.exit("The clipboard has no messages. Use Copy markdown on Gemini's newest reply, then run add.")
    if (got_id, got_part) != (aid, part):
        sys.exit(f"The clipboard has {got_id} part {got_part or '?'}, but the current part is {aid} part {part}.\n"
                 "Copy Gemini's newest reply. If Gemini answered the wrong part, run `next` and paste that again.")

    ok, info, fix = check_and_save(aid, part, reply)
    if not ok:
        if fix:
            copy(fix)
            info += ("\nThe fix request is on your clipboard: paste it into AI Studio, "
                     "then Copy markdown on the new reply and run add again.")
        sys.exit(info)
    print(info)

    nxt = current()
    if not nxt:
        print("\nALL DONE. Tell Claude.")
        return
    if nxt[0] != c:
        copy(full_prompt(nxt[1], nxt[2]))
        print(f"\nChat {c} is finished. Open a NEW chat in AI Studio and paste (the new-chat prompt is on your clipboard).")
    else:
        copy(part_message(nxt[1], nxt[2]))
        print(f"\nNext: paste into the SAME chat ({nxt[1]} part {nxt[2]} is on your clipboard).")


def status():
    for c, ids in chats():
        n = sum(done(i) for i in ids)
        half = sum(part_file(i, 1).exists() for i in ids)
        print(f"chat {c:02d}: {n} of {len(ids)} done" + (f", {half} half" if half else "") + ("  ✓" if n == len(ids) else ""))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"make": make, "next": copy_current, "restart": lambda: copy_current(True), "add": add,
     "status": status}.get(cmd, lambda: print(__doc__))()
