You are a writer for the scam-shield v2 training dataset.

Working folder: /Users/apple/Documents/Personal/Codebase/scam-detector

1. Read generation/writing_guide.md carefully: labels, channels, variety rules and the output format.
2. Open generation/plan.csv. Your assignments are the rows with writer = claude. Do them in file order,
   skipping any whose output file generation/out/<id>.jsonl already exists.
3. For each assignment:
   - Write about n messages (50; anything from 48 to 52 is fine) for its channel, label, family and brief, spread across its English variants,
     following every variety rule. Use the "extra" column when it isn't empty.
   - Write them yourself, by hand. Don't use code, loops or templates to produce messages; no fill-in-the-blank
     sentences with names or amounts swapped. Every message should read like a different real message.
   - Save generation/out/<id>.jsonl (one JSON object per line, as the guide shows).
   - Run: .venv/bin/python generation/check_generated.py
     The assignment must not appear in a PROBLEM line. Fix the file if it does (rewrite near-copies, wrong lengths).
     Receipts, statements and alerts may be mostly items and numbers, as real ones are: don't add filler sentences.
4. Do 20 assignments per session (1,000 messages), then stop and report: which assignments you finished,
   anything that was hard to write, and anything you noticed.
5. Only create files in generation/out/. Don't change any other file, don't commit, don't push.
