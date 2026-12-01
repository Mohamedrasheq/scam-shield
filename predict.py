"""
Live checker: is this message a scam, spam or safe?

Usage:
  .venv/bin/python predict.py "Your parcel is on hold, pay $1.99 at usps-redeliver.top"   -> one message
  .venv/bin/python predict.py                                                           -> type or paste messages

In the typing mode, a pasted message with several lines is checked as ONE message.
Type q (or press Ctrl+D) to quit.

Uses the fine-tuned v2 model (local models/scam-shield-v2, or rasheq/scam-shield-distilbert v2.0.0
from Hugging Face) and the SAME cleaning as training (text_utils.prepare_v2): phones / emails / long
numbers become <PHONE_NUMBER>, <EMAIL_ADDRESS>, <NUMBER>; links keep only their domain name.
"""

import logging as pylog
import os
import re
import select
import sys

# Hide a harmless PyTorch warning on macOS
pylog.getLogger("torch.distributed.elastic.multiprocessing.redirects").setLevel(pylog.ERROR)
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer
from transformers.utils import logging

from text_utils import prepare_v2

logging.set_verbosity_error()
logging.disable_progress_bar()

# Use the locally trained model if present, else download the released one from Hugging Face
LOCAL_MODEL = "models/scam-shield-v2"
HUB_MODEL, HUB_VERSION = "rasheq/scam-shield-distilbert", "v2.0.0"
MAX_LEN = 256   # same as training
MIN_WORDS = 3   # same rule as training: shorter messages were removed, so the model can't judge them
device = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"

if os.path.isdir(LOCAL_MODEL):
    source = {"pretrained_model_name_or_path": LOCAL_MODEL}
else:
    source = {"pretrained_model_name_or_path": HUB_MODEL, "revision": HUB_VERSION}
tokenizer = AutoTokenizer.from_pretrained(**source)
model = AutoModelForSequenceClassification.from_pretrained(**source).to(device).eval()
LABELS = [model.config.id2label[i].lower() for i in range(model.config.num_labels)]   # safe, spam, scam
TAGS = {"scam": "🚨 SCAM", "spam": "📢 SPAM", "safe": "✅ SAFE"}


def check(text):
    cleaned = prepare_v2(text)
    words = len(re.findall(r"[A-Za-z]{2,}", re.sub(r"<[A-Z_]+>", " ", cleaned)))
    if words < MIN_WORDS:
        print(f"\n➖ TOO SHORT to judge (needs at least {MIN_WORDS} words)\n  Model saw: {cleaned}\n")
        return
    enc = tokenizer(cleaned, truncation=True, max_length=MAX_LEN, return_tensors="pt").to(device)
    with torch.no_grad():
        probs = torch.softmax(model(**enc).logits, dim=-1)[0].tolist()
    scores = dict(zip(LABELS, probs))
    best = max(scores, key=scores.get)
    detail = ", ".join(f"{l} {scores[l]:.0%}" for l in ("scam", "spam", "safe") if l in scores)
    print(f"\n{TAGS.get(best, best.upper())}  ({detail})\n  Model saw: {cleaned}\n")


PASTE_START, PASTE_END = b"\x1b[200~", b"\x1b[201~"


def enable_paste_mode():
    """Ask the terminal to wrap pastes in start/end markers ("bracketed paste"),
    so a multi-line paste is always read as ONE complete message."""
    if not sys.stdin.isatty():
        return
    import atexit
    import termios
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    new = termios.tcgetattr(fd)
    new[3] &= ~termios.ECHOCTL          # don't print the markers as ^[[200~
    termios.tcsetattr(fd, termios.TCSANOW, new)
    sys.stdout.write("\x1b[?2004h")
    sys.stdout.flush()

    def restore():
        sys.stdout.write("\x1b[?2004l")
        sys.stdout.flush()
        termios.tcsetattr(fd, termios.TCSANOW, old)

    atexit.register(restore)


def read_message():
    """Read one message.
    - Pasted text: keep reading until the paste END marker arrives (it comes after the
      last pasted line once Enter is pressed), so no line is left behind.
    - Typed text: one line, sent with Enter.
    - Piped input (tests): read whatever arrives together."""
    fd = sys.stdin.fileno()
    buf = os.read(fd, 65536)             # wait for input
    if not buf:
        return None                      # Ctrl+D
    while True:
        if PASTE_START in buf and PASTE_END not in buf:
            more = os.read(fd, 65536)    # paste not finished yet: wait for the rest
        elif select.select([fd], [], [], 0.05)[0]:
            more = os.read(fd, 65536)    # more input already waiting
        else:
            break
        if not more:
            break
        buf += more
    buf = buf.replace(PASTE_START, b"").replace(PASTE_END, b"")
    return buf.decode("utf-8", errors="replace").strip()


if len(sys.argv) > 1:
    check(" ".join(sys.argv[1:]))
else:
    enable_paste_mode()
    print("Type or paste a message, then press Enter. Type q to quit.")
    while True:
        print("> ", end="", flush=True)
        text = read_message()
        if text is None or text.lower() in {"q", "quit", "exit"}:
            break
        if text:
            check(text)
