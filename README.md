# Scam Shield

An open-source model that reads a text message, chat message or email and says **SCAM**, **SPAM** or **SAFE**.

It is a fine-tuned [DistilBERT](https://huggingface.co/distilbert/distilbert-base-uncased) model trained on real scam reports from around the world, real everyday SMS, real work emails, real phishing and spam emails, and written examples of scams, spam and safe messages across SMS, chat and email. It runs on a normal laptop, so messages never need to leave your device.

**Version 2.0.0** · English only · Code: MIT · Data: CC BY 4.0 (see [Data](#data))

**Try it in your browser:** [rasheq/scam-shield demo](https://huggingface.co/spaces/rasheq/scam-shield) · **Model:** [rasheq/scam-shield-distilbert](https://huggingface.co/rasheq/scam-shield-distilbert) · **Dataset:** [rasheq/scam-shield-sms](https://huggingface.co/datasets/rasheq/scam-shield-sms)

```
$ python predict.py "USPS: Your package is on hold due to an incomplete address. Update within 12 hours: usps-redeliver.top/track"

🚨 SCAM  (scam 99%, spam 0%, safe 1%)
  Model saw: USPS: Your package is on hold due to an incomplete address. Update within 12 hours: usps-redeliver.top
```

## What's new in v2

- **3 answers instead of 2:** scam, spam (unwanted ads) and safe. v1 had to call ads either "scam" or "safe".
- **SMS, chat and email**, not just SMS.
- **Link domains are kept.** v1 turned every link into `<URL>`; v2 keeps the domain (`usps-redeliver.top`), which is often the only clue.

## Results

Test set: **2,126 real messages** (740 safe, 240 spam, 1,146 scam; 1,558 SMS and 568 emails), never used for training or tuning. Messages that share a template (same wording with different names or numbers) are kept in the same split, so a campaign seen in training can't reappear in the test.

### v2 on the test set

| Label | Precision | Recall | F1 |
|---|---|---|---|
| safe | 95.2% | 96.1% | 95.6% |
| spam | 88.9% | 86.7% | 87.8% |
| scam | 96.1% | 96.0% | 96.0% |
| **Overall** | accuracy **95.0%** | | macro-F1 **93.1%** |

By channel: SMS 94.0%, email 97.7%.

### Compared with v1.1.0 and a large AI model

All three models answer the same question: **"is it a scam?"** (spam and safe both count as "not a scam").

| Model | Scams caught | Safe flagged as scam | Spam flagged as scam | Runs on your device |
|---|---|---|---|---|
| v1.1.0 | 99.3% | 26.9% | 90.0% | yes, 256 MB |
| gpt-6-luna (no training, label rules as a prompt) | 80.0% | 0.5% | 10.8% | no, cloud API |
| **v2.0.0** | **96.0%** | **3.0%** | **9.6%** | **yes, 256 MB** |

The large model also scores 87.3% accuracy on the three labels (v2: 95.0%).

**Fair v1 vs v2 check.** v1 was trained on SMS only, and some test messages (or near-copies) were in v1's training data. On the **466 test SMS that v1 never saw, not even as a near-copy**:

| Model | Right on "is it a scam?" | Scams caught | Safe flagged as scam | Spam flagged as scam |
|---|---|---|---|---|
| v1.1.0 | 79.4% | 97.8% | 3.1% | 91.6% |
| **v2.0.0** | **93.1%** | 95.3% | 3.1% | **16.8%** |

v1 catches slightly more scams because it calls almost every ad a scam too.

Every prediction: [`results/run5/test_predictions.csv`](results/run5/test_predictions.csv) · comparison table: [`results/compare/comparison.csv`](results/compare/comparison.csv)

### Read this before trusting the numbers

- **No chat messages in the test set.** Chat is learned from written examples only, so it is untested on real chats.
- **Safe SMS in the test set are mostly personal chats.** Real service SMS (bank alerts, OTPs, receipts) are fewer, and they are where most false alarms happen.
- **Safe emails are older than scam emails.** Safe work emails are from 2000–2002 (Enron) and phishing emails from 2015–2025, so some of the email score may come from writing style rather than content.
- **Some test labels are wrong.** A few public scam reports are real bank or phone-company messages that users reported because a scammer was involved; the text alone looks genuine. They were left as they are.

## Quick start

Needs Python 3.10+ (tested on 3.14, macOS, Apple Silicon).

```bash
git clone https://github.com/Mohamedrasheq/scam-shield.git
cd scam-shield
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The trained model is not stored in this repo (it is 256 MB). `predict.py` downloads v2.0.0 from Hugging Face the first time you run it. If you trained it yourself, put the model folder at `models/scam-shield-v2/` and it is used instead.

## Check messages

```bash
# One message
python predict.py "Hi Mum, I dropped my phone, this is my new number. Can you send me \$300 today?"

# Type or paste messages one by one (multi-line pastes and whole emails work). Type q to quit.
python predict.py
```

You see the answer, all three scores, and the message as the model saw it after cleaning (phone numbers, emails and long numbers are replaced with tags; links keep only their domain). Messages under 3 words are reported as too short to judge.

## Train it yourself

The data steps run on a laptop; training runs in Google Colab on a GPU (L4 or A100, about 20–40 minutes).

The NCSU, Nazario and Enron-Spam files are not stored in this repo: download them from their sources (see [`data/README.md`](data/README.md)) into `data/candidates/ncsu/`, `data/candidates/nazario/` and `data/candidates/enron_spam/`.

```bash
python clean_data_v2.py                    # real sources -> data/processed/clean_v2.csv
python split_data_v2.py                    # processed files -> data/splits_v2/train|val|test.csv
python notebooks/make_colab_bundle.py      # -> scam-shield-colab.zip
```

Then upload `scam-shield-colab.zip` to the top of your Google Drive, open `notebooks/01_train_v2.ipynb` in Colab, choose a GPU runtime and run all cells. The model and results are saved to `scam-shield-outputs/run5/` in your Drive.

The label checks (`review/`) and written messages (`generation/`) use an AI model through an API and are already done; their results are in `data/processed/`.

| Setting | Value |
|---|---|
| Base model | distilbert-base-uncased (67M parameters, all trained) |
| Labels | safe, spam, scam |
| Max length | 256 tokens |
| Batch size | 32 |
| Learning rate | 3e-5, 6% warm-up, then linear decay |
| Class weights | 1 / √(share of the label), so spam (the smallest label) counts more |
| Epochs | up to 4; best model chosen by validation macro-F1, early stop after 2 checks without improvement |
| Precision | bf16 on GPU |

## How it works

1. **Clean** (`text_utils.prepare_v2`): fix broken characters, mask phone numbers, emails and long numbers, and shorten links to their domain (`https://www.usps-redeliver.top/track?id=1` → `usps-redeliver.top`).
2. **Read:** DistilBERT turns the message into a 768-number summary of its meaning.
3. **Decide:** a small classification head turns that summary into three scores: safe, spam and scam. The highest one wins.

## Data

48,382 messages after cleaning. Validation and test use **real messages only**; translated and written messages are used for training only.

| Source | Safe | Spam | Scam | Channel | License |
|---|---|---|---|---|---|
| [IMC 2025 smishing reports](https://github.com/reportsmishing/Smishing-Dataset-IMC25) | 288 | 640 | 8,403 | SMS | CC BY 4.0 |
| IMC 2025, English translations of other languages | 138 | 120 | 4,970 | SMS | CC BY 4.0 |
| [Mishra & Soni SMS phishing](https://data.mendeley.com/datasets/f45bkkt8pr/1) | 4,584 | 382 | 126 | SMS | CC BY 4.0 |
| NCSU "On SMS Phishing Tactics and Infrastructure" (IEEE S&P 2024) | 7 | 193 | 950 | SMS | MIT |
| [Nazario phishing corpus](https://monkey.org/~jose/phishing/) | 6 | 3 | 1,885 | email | CC BY 4.0 |
| [Enron-Spam](https://www2.aueb.gr/users/ion/data/enron-spam/) (Metsis et al., 2006) | 2,500 | 1,193 | 95 | email | public research corpus |
| Written messages (this project) | 12,298 | 2,197 | 7,404 | SMS, chat, email | CC BY 4.0 |

- **Spam vs scam:** spam is an unwanted ad that sells something real; a scam tries to steal money, data or access.
- **Label checks:** real messages with unclear labels and every written safe or spam message were re-labelled by an AI model that did not see the original label. Messages where the two disagreed were removed, not relabelled.
- **Written messages** were made from varied "cards" (situation, country, tone, length, layout, link style) and checked for template twins, so they don't all sound the same.

Details on cleaning, masking, de-duplication and the split: [`data/README.md`](data/README.md).

## Known limitations

- **English only.**
- **Real transaction SMS can be flagged as scams**, especially Indian-style payment, recharge and booking alerts with links or amounts.
- **Spam vs scam is a fuzzy line.** Loan, credit card and trading-tip ads are sometimes called scams, and some prize or job scams are called spam.
- **Very short messages** can go either way: short personal texts ("Are you free now? can I call?") can look like the start of a scam, and one-line ads can look safe.
- **Some scams slip through**, such as scams on free hosting sites with an innocent-looking message, or with deliberately broken spelling.
- **Links from scam reports are hidden.** Public scam reports already replace links with `<URL>`, so the model can't learn from those domains, and scam reports without a visible link are harder.
- **Label noise:** some public scam reports are real messages that users were unsure about.
- **It is a helper, not a guarantee.** Never treat a SAFE result as proof that a message is safe.

## Roadmap

- More real safe service messages (bank alerts, OTPs, receipts) from more countries.
- Real chat messages in the test set.
- More languages (multilingual base model).
- Smaller model for browsers and phones.

## Project layout

```
text_utils.py         shared cleaning and masking (prepare_v2 for v2, prepare for v1)
clean_data_v2.py      real sources -> data/processed/clean_v2.csv
review/               AI label checks for real, Enron and written messages
generation/           written gap-fill messages (cards, sameness check, API writer)
split_data_v2.py      build data/splits_v2/ (train / val / test)
notebooks/            Colab training notebook (01_train_v2.ipynb) and the bundle builder
compare_models.py     v1 vs v2 vs large AI model table
predict.py            check messages live
data/                 datasets and their licenses (see data/README.md)
results/run5/         test predictions for the released model (v2.0.0)
results/compare/      comparison table
clean_data.py, split_data.py, finetune.py, make_report.py   the v1 pipeline (kept for reference)
```

## Credits

- **Datasets:** Agarwal, Papasavva, Suarez-Tangil and Vasek (IMC 2025); Mishra and Soni (Mendeley Data, 2022); Nahapetyan et al. (NCSU, IEEE S&P 2024); Jose Nazario (phishing corpus); Metsis, Androutsopoulos and Paliouras (Enron-Spam, 2006). Full citations in [`data/README.md`](data/README.md).
- **Base model:** DistilBERT by Hugging Face (Sanh et al., 2019), Apache-2.0.

## License

Code: [MIT](LICENSE). Data: CC BY 4.0 where the source allows it (credit the original authors); see [`data/README.md`](data/README.md). Base model: Apache-2.0.
