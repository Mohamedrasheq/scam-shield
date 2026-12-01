# Data

All training and test data used by this project, with sources and licenses.

## Folders (v2)

| Folder / file | What | Made by |
|---|---|---|
| `raw/imc2025/` | Real scam (smishing) messages reported by the public, 66 languages | Agarwal et al., IMC 2025 |
| `raw/mishra_soni/` | Real SMS messages labelled ham / spam / smishing | Mishra & Soni, 2022 |
| `raw/synthetic_safe/`, `raw/synthetic_v2/` | Earlier written safe messages and hard cases (from v1) | This project |
| `candidates/` (not in the repo) | NCSU SMS phishing, Nazario phishing emails, Enron-Spam: download from the sources below | See sources |
| `processed/clean_v2_reviewed.csv` | All real and earlier written sources, cleaned and label-checked | `clean_data_v2.py`, `review/merge_v2.py` |
| `processed/enron_safe_v2.csv` | 2,500 real Enron work emails (safe) | `review/add_enron.py` |
| `processed/enron_spam_reviewed_v2.csv` | Enron spam emails, label-checked into spam or scam | `review/add_enron.py`, `review/merge_v2.py` |
| `processed/generated_v2_checked.csv` | Written gap-fill messages (SMS, chat, email), label-checked | `generation/`, `review/teacher_synth.py` |
| `splits_v2/` | `train.csv`, `val.csv`, `test.csv` and `split_report.txt` | `split_data_v2.py` |
| `processed/clean.csv`, `splits/` | The v1 data (scam / safe, SMS only) | `clean_data.py`, `split_data.py` |

## Labels

- **scam:** tries to steal money, data or access (phishing, fake delivery, fake bank, investment, romance, job and prize scams…).
- **spam:** an unwanted ad or promotion that sells something real.
- **safe:** a normal message: personal chats, work emails, real bank alerts, OTPs, receipts, deliveries, newsletters you signed up for.

The label must be clear from the text alone.

## How the data is built

1. **Load:** each source becomes `text`, `label`, `family` (scam type), `channel` (sms / chat / email), `origin` (real / translated / written) and `source`.
2. **English only:** IMC by its language field, others by a simple English check. Non-English IMC reports are used through their English translations.
3. **Fix and mask:** repair broken characters; phone numbers → `<PHONE_NUMBER>`, emails → `<EMAIL_ADDRESS>`, long numbers → `<NUMBER>`; links keep only their domain (`usps-redeliver.top`). About 30% of links in every label are shown as `<URL>`, because IMC reports always hide links, so `<URL>` alone can't mean "scam".
4. **Remove junk:** messages with fewer than 3 real words.
5. **Fix labels:** the v1 hand-review list, plus IMC reports that are clearly real messages.
6. **Remove duplicates:** exact copies, same-pattern copies (at most 3 per template) and near-duplicates (90%+ similar). Patterns that appear with two different labels are dropped.
7. **Label check:** an AI model re-labels unclear real messages, Enron spam, and every written safe or spam message without seeing the original label. Disagreements are removed, not relabelled.
8. **Written messages:** made from varied message cards (situation, country, tone, length, layout, link style) and checked for template twins (same wording once names, brands and numbers are hidden).
9. **Split:** real messages are split 80 / 10 / 10 with the same label, channel and source mix in each. Messages that share a template stay in the same split. Validation and test use **real messages only**; translated and written messages are used for training only.

## Final counts (v2)

| Split | Safe | Spam | Scam | Total |
|---|---|---|---|---|
| Train | 18,343 | 4,247 | 21,540 | 44,130 |
| Validation | 738 | 241 | 1,147 | 2,126 |
| Test | 740 | 240 | 1,146 | 2,126 |

Train by channel: 29,269 SMS, 9,313 email, 5,548 chat. Validation and test: SMS and email only (no real chat source yet).

## Known issues

- No real chat messages; chat is learned from written examples only.
- Safe SMS in validation and test are mostly personal chats; real service SMS are few.
- Safe emails (Enron, 2000–2002) are older than phishing emails (2015–2025).
- Some IMC reports are real bank or phone-company messages that users reported because a scammer was involved. The text alone looks genuine.
- IMC links are always hidden as `<URL>`, so the model can't learn from those domains.

## Sources and licenses

**IMC 2025 smishing dataset** (CC BY 4.0) — https://github.com/reportsmishing/Smishing-Dataset-IMC25

> Sharad Agarwal, Antonis Papasavva, Guillermo Suarez-Tangil, Marie Vasek. *Fishing for Smishing: Understanding SMS Phishing Infrastructure and Strategies by Mining Public User Reports.* ACM Internet Measurement Conference (IMC '25), 2025. https://doi.org/10.1145/3730567.3764431

**SMS Phishing Dataset for Machine Learning and Pattern Recognition** (CC BY 4.0) — https://data.mendeley.com/datasets/f45bkkt8pr/1

> Sandhya Mishra, Devpriya Soni. *SMS Phishing Dataset for Machine Learning and Pattern Recognition.* Mendeley Data, V1, 2022. https://doi.org/10.17632/f45bkkt8pr.1

**SMS phishing data releases** (MIT)

> Aleksandr Nahapetyan, Sathvik Prasad, Kevin Childs, Adam Oest, Yeganeh Ladwig, Alexandros Kapravelos, Bradley Reaves. *On SMS Phishing Tactics and Infrastructure.* IEEE Symposium on Security and Privacy, 2024.

**Phishing corpus** (CC BY 4.0) — Jose Nazario, https://monkey.org/~jose/phishing/ (2015–2025 files used; the collector's name and domain are removed from the text).

**Enron-Spam** (public research corpus) — https://www2.aueb.gr/users/ion/data/enron-spam/

> Vangelis Metsis, Ion Androutsopoulos, Georgios Paliouras. *Spam Filtering with Naive Bayes – Which Naive Bayes?* Conference on Email and Anti-Spam (CEAS), 2006.

**Written messages** (CC BY 4.0, this project) — written with AI models for this project and checked for duplicates, template twins and label errors. Brands, names and details are fictional examples.

Files in `processed/` and `splits_v2/` are derived from the sources above and keep each source's license. Please credit the original authors when you use them.
