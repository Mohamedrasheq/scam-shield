# Changelog

## 2.0.0 — 2026-12-01

Three labels, three channels, and link domains.

- **3 labels:** safe, spam and scam (v1: scam and safe). Ads are now spam instead of being forced into scam or safe.
- **SMS, chat and email** (v1: SMS only).
- **Link domains kept** (`usps-redeliver.top`) instead of a plain `<URL>` tag (`text_utils.prepare_v2`).
- New real sources: NCSU SMS phishing (IEEE S&P 2024), Nazario phishing emails (2015–2025), Enron-Spam work and spam emails, and English translations of non-English IMC reports.
- About 22,000 written messages for gaps (safe services, spam, chat, email), made from varied message cards and checked for template twins.
- AI label checks: unclear real messages and written safe/spam messages were re-labelled without seeing the original label; disagreements were removed.
- New split (`split_data_v2.py`): validation and test are real messages only, and messages sharing a template stay in the same split.
- Training moved to a Colab notebook (`notebooks/01_train_v2.ipynb`): max length 256, class weights, best model by validation macro-F1.
- `predict.py` shows all three scores and uses v2.0.0.
- Test set (2,126 real messages): accuracy 95.0%, macro-F1 93.1%, scams caught 96.0%, safe flagged as scam 3.0%.
- On test SMS that v1 never saw: right on "is it a scam?" 79.4% (v1.1.0) → **93.1%** (v2.0.0); ads flagged as scam 91.6% → 16.8%.
- Compared with a large AI model used without training (gpt-6-luna): scams caught 80.0% → 96.0%.

## 1.1.0 — 2026-11-16

Better model, same way to use it.

- New training data: 4,000 written hard cases, scams and safe messages (`data/raw/synthetic_v2/`), used for training only.
- Removed 163 IMC reports that are not scams after a hand review (`data/raw/imc2025/label_fixes.csv`).
- Validation and test sets now stay the same between runs (`split_data.py`; `--fresh` makes a new split).
- Masking also treats `.example` addresses as links.
- New **Test B**: 400 unseen messages written by a different AI, with an HTML report (`make_test_b_report.py`).
- Released model is run 4. `predict.py` uses the local run 4 model, or v1.1.0 from Hugging Face.
- Test B: accuracy 75.2% → **91.5%**, scams caught 67% → **89%**, false alarms 17% → **6%**.
- Held-out test set (1,510 real messages): accuracy 98.5%, precision 99.0%, recall 98.8%, F1 98.9%, false alarm rate 2.2%.

## 1.0.0 — 2026-11-12

First public release.

- Data pipeline: cleaning, masking and de-duplication of 3 sources (`clean_data.py`, `text_utils.py`).
- Train / validation / test split with real-only validation and test sets (`split_data.py`).
- Fine-tuned DistilBERT classifier: scam vs safe (`finetune.py`).
- Results report as an image and a local HTML page (`make_report.py`).
- Live checker for single and pasted multi-line messages (`predict.py`).
- Test results on 1,531 real held-out messages: accuracy 97.8%, precision 98.7%, recall 98.2%, F1 98.4%, false alarm rate 3.0%.
