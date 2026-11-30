"""
Sameness check: catches messages that are the same template with names, brands and numbers swapped.

The near-copy check in check_generated.py compares characters, so "Dear Tom, your BT bill is ready" and
"Dear Ann, your Virgin bill is ready" look different to it. Here every name, brand and number is replaced by
a placeholder first, then messages are compared by their word patterns.

  .venv/bin/python generation/sameness.py generation/out/<id>.jsonl [...]   score files
"""

import json
import re
import sys

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

PAIR_SIMILAR = 0.55     # two messages this similar (after masking) count as "same template"
MAX_SAMEY = 0.35        # a reply fails when more than this share has a same-template partner (real data: 0-30%)


def skeleton(text):
    t = re.sub(r"\S+@\S+|https?://\S+|\b[\w-]+(\.[\w-]+)+\b", " LINK ", text)   # links, emails, domains
    t = re.sub(r"[\d][\d,.:/-]*", " N ", t)                                       # numbers, dates, amounts
    t = re.sub(r"\b[A-Z][\w'&-]*", " X ", t)                                       # capitalised words: names, brands
    return re.sub(r"\s+", " ", t).lower().strip()


def samey(texts):
    """(share of messages that have a same-template partner, list of (i, j, similarity) pairs)"""
    if len(texts) < 3:
        return 0.0, []
    sk = [skeleton(t) for t in texts]
    vec = TfidfVectorizer(analyzer="word", ngram_range=(2, 4), token_pattern=r"[a-z]+").fit_transform(sk)
    sim = cosine_similarity(vec)
    pairs, flagged = [], set()
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            if sim[i, j] >= PAIR_SIMILAR:
                pairs.append((i, j, round(float(sim[i, j]), 2)))
                flagged |= {i, j}
    return len(flagged) / len(texts), pairs


def reused_numbers(texts):
    """Numbers of 4+ digits that appear in several messages (e.g. the same order id over and over)."""
    seen = {}
    for k, t in enumerate(texts):
        for n in set(re.findall(r"\d{4,}", t)):
            seen.setdefault(n, set()).add(k)
    return {n: len(ks) for n, ks in seen.items() if len(ks) >= 3}


if __name__ == "__main__":
    for path in sys.argv[1:]:
        texts = [json.loads(l)["text"] for l in open(path) if l.strip()]
        share, pairs = samey(texts)
        flag = "TOO SAMEY" if share > MAX_SAMEY else "ok"
        print(f"{share:5.0%} samey  {len(pairs):4d} pairs  reused numbers {len(reused_numbers(texts)):2d}  {flag:9s}  {path}")


def keep_distinct(texts):
    """Indexes to keep: walk in order and drop any message that is a same-template twin of one already kept."""
    if len(texts) < 2:
        return list(range(len(texts)))
    sk = [skeleton(t) for t in texts]
    vec = TfidfVectorizer(analyzer="word", ngram_range=(2, 4), token_pattern=r"[a-z]+").fit_transform(sk)
    sim = cosine_similarity(vec)
    kept = []
    for i in range(len(texts)):
        if all(sim[i, j] < PAIR_SIMILAR for j in kept):
            kept.append(i)
    return kept
