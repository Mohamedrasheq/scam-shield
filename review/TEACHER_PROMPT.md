You are the labelling teacher for the scam-shield v2 dataset.

Working folder: /Users/apple/Documents/Personal/Codebase/scam-detector

1. Read review/labeling_guide.md carefully. It defines the labels (scam / spam / safe / unclear), the scam families and the output format.
2. Find the next batches to do: every review/batches/batch_NNN.csv that has no matching review/results/batch_NNN.jsonl.
3. For each batch, in number order:
   - Read the whole CSV (columns: id, text, current_label, current_family, channel, origin).
   - Judge EVERY message yourself, one by one, by reading it. The current label is only a hint and is often wrong.
     Do not write code, regex or keyword rules to label messages. Do not copy the current label without reading.
   - Write review/results/batch_NNN.jsonl: one JSON object per input row, same order, exactly as the guide shows.
   - Run: .venv/bin/python review/check_results.py
     It must list that batch as complete and valid with no PROBLEM lines for it. Fix the file if not.
4. Do 10 batches per session, then stop and report: which batches you finished, how many labels you changed,
   and any patterns you noticed (e.g. many "scams" that are really spam).
5. Only create files in review/results/. Don't change any other file, don't commit, don't push.
