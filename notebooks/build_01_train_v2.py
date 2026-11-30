"""Builds notebooks/01_train_v2.ipynb for scam-shield v2.
Run: .venv/bin/python notebooks/build_01_train_v2.py"""
import json
from pathlib import Path

cells = []


def md(text):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": text.strip("\n")})


def code(text):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text.strip("\n")})


md("""
# Scam Shield · v2 training (safe / spam / scam)

What this notebook does:

1. Fine-tunes **DistilBERT from scratch** (not from v1) on `splits_v2/train.csv` with **3 labels**: safe, spam, scam.
2. Keeps the **best model by validation macro-F1** (real messages only), with early stopping.
3. Tests that best model **once** on the locked test set (2,126 real messages).
4. Compares with **v1.1.0** on the same test set, as "scam vs not scam" (v1 has no spam label).

Everything (model, scores, mistakes, all test predictions, graph) is saved to Google Drive in `scam-shield-outputs/run5/`.

**Before running:**

- Upload `scam-shield-colab.zip` to the top of your Google Drive (My Drive).
- **Runtime → Change runtime type → L4 or A100.**
- Then **Runtime → Run all**. About 15-30 minutes in total.

No tokens or secrets needed. Nothing is uploaded anywhere except your own Drive.
""")

code(r'''
# 1. Setup: mount Drive and unpack the project files
from google.colab import drive
drive.mount('/content/drive')

import zipfile, pathlib, shutil, sys
DRIVE = pathlib.Path('/content/drive/MyDrive')
PROJECT = pathlib.Path('/content/scam-shield')

BUNDLE = DRIVE / 'scam-shield-colab.zip'
if not BUNDLE.exists():
    found = sorted(DRIVE.rglob('scam-shield-colab*.zip'), key=lambda p: p.stat().st_mtime, reverse=True)
    assert found, f'scam-shield-colab.zip not found anywhere in {DRIVE}'
    BUNDLE = found[0]
print('using bundle:', BUNDLE)

if PROJECT.exists():
    shutil.rmtree(PROJECT)
with zipfile.ZipFile(BUNDLE) as z:
    z.extractall(PROJECT)
for need in ['splits_v2/train.csv', 'splits_v2/val.csv', 'splits_v2/test.csv', 'text_utils.py', 'sameness.py', 'v1_train.csv']:
    assert (PROJECT / need).exists(), f'{need} missing: rebuild and upload scam-shield-colab.zip'
sys.path.insert(0, str(PROJECT))

RUN = 'run5'
OUT = DRIVE / 'scam-shield-outputs' / RUN
MODEL_DIR = OUT / 'model'
OUT.mkdir(parents=True, exist_ok=True)
print('results folder:', OUT)
''')

code(r'''
# 2. Install and check the GPU
!pip -q install -U transformers accelerate
import torch, transformers
print('transformers', transformers.__version__, '| torch', torch.__version__)
assert torch.cuda.is_available(), 'No GPU: Runtime -> Change runtime type -> L4 or A100'
print('GPU:', torch.cuda.get_device_name(0), '|', round(torch.cuda.get_device_properties(0).total_memory / 1e9), 'GB',
      '| bf16:', torch.cuda.is_bf16_supported())
''')

md("""
## Settings

- **Base model:** `distilbert-base-uncased` (67M parameters, all trained), new 3-class head.
- **Max length 256 tokens** (v1: 128): emails are longer than SMS. Longer text is cut at the end.
- **Class weights:** spam is the smallest class, so its mistakes count a little more in the loss
  (weight = 1 / sqrt(share), normalised).
- **Best model:** highest validation macro-F1 (the average F1 of the 3 labels, so spam counts as much as scam).
""")

code(r'''
# 3. Settings
BASE_MODEL = 'distilbert/distilbert-base-uncased'
LABELS = ['safe', 'spam', 'scam']
MAX_LEN = 256
BATCH_SIZE = 32
EPOCHS = 4
LR = 3e-5
WARMUP = 0.06
PATIENCE = 2          # stop after 2 epochs in a row that don't beat the best val macro-F1
EVAL_EVERY = 200      # check validation every N steps (for the graph and best-model choice)
SEED = 42

import random, numpy as np
random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
DTYPE = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
''')

code(r'''
# 4. Load the splits
import pandas as pd
L2I = {l: i for i, l in enumerate(LABELS)}

def load(name):
    f = pd.read_csv(PROJECT / 'splits_v2' / f'{name}.csv', keep_default_na=False)
    f['y'] = f['label'].map(L2I)
    assert f['y'].notna().all(), f'unknown label in {name}'
    return f

train_df, val_df, test_df = load('train'), load('val'), load('test')
for name, f in [('train', train_df), ('val', val_df), ('test', test_df)]:
    c = f['label'].value_counts()
    print(f"{name:5s} {len(f):6,} | " + ' | '.join(f"{l} {c.get(l, 0):,}" for l in LABELS)
          + ' | channels: ' + ', '.join(f'{k} {v:,}' for k, v in f['channel'].value_counts().items()))

share = train_df['label'].value_counts(normalize=True)
w = torch.tensor([1 / np.sqrt(share[l]) for l in LABELS])
CLASS_W = (w / w.mean()).float()
print('class weights:', dict(zip(LABELS, [round(x, 2) for x in CLASS_W.tolist()])))
''')

code(r'''
# 5. Tokenizer + model
from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup
tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
tokenizer.add_tokens(['<URL>', '<PHONE_NUMBER>', '<EMAIL_ADDRESS>', '<NUMBER>'])   # masking tags = one token each
model = AutoModelForSequenceClassification.from_pretrained(
    BASE_MODEL, num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I)
model.resize_token_embeddings(len(tokenizer))
model.cuda()

lens = [len(x) for x in tokenizer(train_df['text'].sample(min(3000, len(train_df)), random_state=SEED).tolist())['input_ids']]
print(f'token length (sample of train): median {int(np.median(lens))}, 95% {int(np.percentile(lens, 95))}, '
      f'cut at {MAX_LEN}: {np.mean(np.array(lens) > MAX_LEN):.1%} of messages')
''')

code(r'''
# 6. Training helpers
import torch.nn.functional as F
from sklearn.metrics import f1_score

def batches(frame, shuffle=False, bs=BATCH_SIZE):
    idx = np.random.permutation(len(frame)) if shuffle else np.arange(len(frame))
    texts, ys = frame['text'].tolist(), frame['y'].tolist()
    for i in range(0, len(idx), bs):
        b = idx[i:i + bs]
        enc = tokenizer([texts[j] for j in b], truncation=True, max_length=MAX_LEN, padding=True, return_tensors='pt')
        enc = {k: v.cuda() for k, v in enc.items()}
        yield enc, torch.tensor([ys[j] for j in b]).cuda()

@torch.no_grad()
def predict(frame):
    model.eval()
    probs, loss = [], 0.0
    for enc, y in batches(frame, bs=128):
        with torch.autocast('cuda', dtype=DTYPE):
            logits = model(**enc).logits.float()
        loss += F.cross_entropy(logits, y, reduction='sum').item()
        probs.append(torch.softmax(logits, -1).cpu())
    probs = torch.cat(probs).numpy()
    return probs, loss / len(frame)

def macro_f1(frame, probs):
    return f1_score(frame['y'], probs.argmax(1), average='macro')
''')

code(r'''
# 7. Train (best model by validation macro-F1 is saved to Drive)
import time, json
steps_per_epoch = (len(train_df) + BATCH_SIZE - 1) // BATCH_SIZE
total = steps_per_epoch * EPOCHS
opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
sched = get_linear_schedule_with_warmup(opt, int(WARMUP * total), total)
cw = CLASS_W.cuda()

history = {'run': RUN, 'settings': dict(base_model=BASE_MODEL, labels=LABELS, max_len=MAX_LEN, batch_size=BATCH_SIZE,
           epochs=EPOCHS, lr=LR, warmup=WARMUP, class_weights=CLASS_W.tolist(), seed=SEED),
           'steps_per_epoch': steps_per_epoch, 'points': [], 'epochs': []}
best_f1, bad, step = -1.0, 0, 0
t0 = time.time()
for epoch in range(1, EPOCHS + 1):
    best_at_start = best_f1
    model.train()
    window = []
    for enc, y in batches(train_df, shuffle=True):
        with torch.autocast('cuda', dtype=DTYPE):
            logits = model(**enc).logits.float()
        loss = F.cross_entropy(logits, y, weight=cw)
        opt.zero_grad(); loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step(); sched.step()
        step += 1
        window.append(loss.item())
        if step % EVAL_EVERY == 0:
            vp, vl = predict(val_df); vf = macro_f1(val_df, vp)
            history['points'].append({'step': step, 'train_loss': float(np.mean(window)), 'val_loss': vl, 'val_macro_f1': vf})
            print(f'epoch {epoch} step {step:5d}/{total} | train loss {np.mean(window):.4f} | val loss {vl:.4f} | '
                  f'val macro-F1 {vf:.4f} | {time.time() - t0:.0f}s')
            window = []
            if vf > best_f1:
                best_f1 = vf
                model.save_pretrained(MODEL_DIR); tokenizer.save_pretrained(MODEL_DIR)
                print(f'   saved best model (val macro-F1 {vf:.4f})')
            model.train()
    vp, vl = predict(val_df); vf = macro_f1(val_df, vp)
    if vf > best_f1:
        best_f1 = vf
        model.save_pretrained(MODEL_DIR); tokenizer.save_pretrained(MODEL_DIR)
    history['epochs'].append({'epoch': epoch, 'val_loss': vl, 'val_macro_f1': vf, 'best_so_far': best_f1,
                              'seconds': round(time.time() - t0)})
    print(f'== end of epoch {epoch}: val macro-F1 {vf:.4f} (best {best_f1:.4f})')
    bad = 0 if best_f1 > best_at_start else bad + 1     # an epoch "counts" if it beat the best at any point
    if bad >= PATIENCE:
        print('Early stop: validation macro-F1 stopped improving.')
        break
history['best_val_macro_f1'] = best_f1
print(f'training done in {(time.time() - t0) / 60:.1f} min, best val macro-F1 {best_f1:.4f}')
''')

md("""
## Test (once) on the locked test set

2,126 **real** messages (SMS and email; there are no real chats). Reported:

- **Per label:** precision (when it says X, how often it's right), recall (share of X it finds), F1.
- **Scams caught** and **false alarms** (safe messages called scam): the two numbers that matter most to users.
- Scores per channel and per source, and every mistake in `test_mistakes.csv`.
""")

code(r'''
# 8. Test the best model once
from sklearn.metrics import classification_report, confusion_matrix
model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR).cuda()
probs, test_loss = predict(test_df)
pred = probs.argmax(1)
y = test_df['y'].values

report = classification_report(y, pred, target_names=LABELS, digits=3, output_dict=True)
print(classification_report(y, pred, target_names=LABELS, digits=3))
cm = confusion_matrix(y, pred, labels=[0, 1, 2])
print('confusion (rows = truth, cols = prediction):', LABELS)
print(cm)

scam, safe = L2I['scam'], L2I['safe']
caught = (pred[y == scam] == scam).mean()
false_alarm = (pred[y == safe] == scam).mean()
not_scam_flagged = (pred[y != scam] == scam).mean()
print(f'\nscams caught: {caught:.1%} ({(pred[y == scam] == scam).sum()} of {(y == scam).sum()})')
print(f'false alarms (safe called scam): {false_alarm:.1%} ({(pred[y == safe] == scam).sum()} of {(y == safe).sum()})')
print(f'spam called scam: {(pred[y == L2I["spam"]] == scam).mean():.1%}')

test_df = test_df.assign(pred=[LABELS[i] for i in pred], **{f'p_{l}': probs[:, i] for i, l in enumerate(LABELS)})
print('\naccuracy per channel / source:')
print(test_df.assign(ok=test_df['pred'] == test_df['label']).groupby(['channel', 'source'])['ok']
      .agg(['mean', 'count']).round(3).to_string())

history['test'] = {'rows': len(test_df), 'loss': test_loss, 'accuracy': report['accuracy'],
                   'macro_f1': report['macro avg']['f1-score'],
                   'per_label': {l: {k: report[l][k] for k in ('precision', 'recall', 'f1-score', 'support')} for l in LABELS},
                   'scams_caught': float(caught), 'false_alarm_rate': float(false_alarm),
                   'not_scam_flagged_scam': float(not_scam_flagged), 'confusion': cm.tolist()}
mistakes = test_df[test_df['pred'] != test_df['label']]
mistakes[['text', 'label', 'pred', 'p_safe', 'p_spam', 'p_scam', 'channel', 'source', 'family']].to_csv(
    OUT / 'test_mistakes.csv', index=False)
print(f'\n{len(mistakes)} mistakes saved -> {OUT / "test_mistakes.csv"}')
''')

md("""
## Compare with v1.1.0 (same test set)

v1.1.0 only knows **scam / safe** and hides every link as `<URL>`. So both models are scored on
**"is it a scam?"** (spam and safe both count as "not scam"), and v1 gets the text masked its own way.

v1's training data overlaps with some of these test messages (it had a different split), which helps v1.
So the comparison is shown on 4 sets, from least to most fair:

1. all test messages
2. messages v1 never saw word for word
3. messages v1 never saw, **not even as a near-copy** (same template with names / numbers / links swapped)
4. set 3, **SMS only** (v1 was trained on SMS only, so this is home ground for both models) <- the main number

Still not perfectly fair: the test labels follow v2's labelling rules. The truly fair test is the new Test B.
""")

code(r'''
# 9. v1.1.0 on the same test set
from text_utils import mask
v1_name = 'rasheq/scam-shield-distilbert'
v1_tok = AutoTokenizer.from_pretrained(v1_name)
v1 = AutoModelForSequenceClassification.from_pretrained(v1_name).cuda().eval()
v1_scam = [i for i, l in v1.config.id2label.items() if l.lower() == 'scam'][0]

v1_texts = [mask(t) for t in test_df['text']]          # domains -> <URL>, as v1 expects
v1_p = []
with torch.no_grad():
    for i in range(0, len(v1_texts), 128):
        enc = v1_tok(v1_texts[i:i + 128], truncation=True, max_length=128, padding=True, return_tensors='pt').to('cuda')
        v1_p.append(torch.softmax(v1(**enc).logits.float(), -1)[:, v1_scam].cpu())
v1_p = torch.cat(v1_p).numpy()

from sameness import skeleton
norm = lambda s: s.str.lower().str.replace(r'\s+', ' ', regex=True).str.strip()
template = lambda texts: [' '.join(skeleton(t).split()[:15]) for t in texts]
v1_train_text = pd.read_csv(PROJECT / 'v1_train.csv', keep_default_na=False)['text']
v1_train, v1_train_tpl = set(norm(v1_train_text)), set(template(v1_train_text))
unseen = ~norm(pd.Series(v1_texts)).isin(v1_train).values & ~norm(test_df['text']).isin(v1_train).values
unseen_tpl = unseen & ~pd.Series(template(v1_texts)).isin(v1_train_tpl).values
sms = (test_df['channel'] == 'sms').values

def binary(is_scam_pred, mask_rows):
    t = (test_df['label'].values == 'scam')[mask_rows]; p = is_scam_pred[mask_rows]
    lab = test_df['label'].values[mask_rows]
    return {'messages': int(mask_rows.sum()), 'scams caught': float(p[t].mean()),
            'safe flagged as scam': float(p[lab == 'safe'].mean()), 'spam flagged as scam': float(p[lab == 'spam'].mean()),
            'accuracy': float((p == t).mean())}

rows = []
for name, m in [('1. all test messages', np.ones(len(test_df), bool)), ('2. v1 never saw (exact)', unseen),
                ('3. v1 never saw (not even a near-copy)', unseen_tpl), ('4. = 3, SMS only  <- main', unseen_tpl & sms)]:
    rows.append({'set': name, 'model': 'v1.1.0', **binary(v1_p > 0.5, m)})
    rows.append({'set': name, 'model': 'v2 (run5)', **binary(pred == scam, m)})
compare = pd.DataFrame(rows)
print(compare.to_string(index=False, float_format=lambda x: f'{x:.1%}'))
history['compare_v1'] = rows

# every test prediction, for the final comparison with the other models (run on the Mac)
test_df.assign(v1_p_scam=v1_p, v1_unseen=unseen, v1_unseen_template=unseen_tpl)[
    ['text', 'label', 'channel', 'source', 'family', 'pred', 'p_safe', 'p_spam', 'p_scam',
     'v1_p_scam', 'v1_unseen', 'v1_unseen_template']].to_csv(OUT / 'test_predictions.csv', index=False)
print('saved', OUT / 'test_predictions.csv')
''')

code(r'''
# 10. Save history + one results graph
import matplotlib.pyplot as plt
with open(OUT / 'history.json', 'w') as f:
    json.dump(history, f, indent=2)

fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(17, 4.8), gridspec_kw={'width_ratios': [1.5, 1.1, 0.9]})
fig.suptitle(f'Scam Shield v2 ({RUN}) - DistilBERT, 3 labels', fontsize=13)
xs = [p['step'] / steps_per_epoch for p in history['points']]
a1.plot(xs, [p['train_loss'] for p in history['points']], lw=2, label='train loss')
a1.plot(xs, [p['val_loss'] for p in history['points']], lw=2, label='val loss')
a1b = a1.twinx(); a1b.plot(xs, [p['val_macro_f1'] for p in history['points']], color='green', lw=1.5, label='val macro-F1')
a1.set_xlabel('epoch'); a1.set_ylabel('loss'); a1b.set_ylabel('val macro-F1'); a1.grid(alpha=0.3)
a1.legend(loc='upper left'); a1b.legend(loc='upper right'); a1.set_title('Training')

names = [f'{l} F1' for l in LABELS] + ['scams caught', 'false alarms']
vals = [report[l]['f1-score'] for l in LABELS] + [caught, false_alarm]
bars = a2.bar(names, vals, color=['#4C72B0'] * 3 + ['#55A868', '#C44E52'])
a2.bar_label(bars, labels=[f'{v:.1%}' for v in vals], padding=2)
a2.set_ylim(0, 1.1); a2.tick_params(axis='x', rotation=20); a2.set_title(f'Test ({len(test_df):,} real messages)')

a3.imshow(cm, cmap='Blues')
for i in range(3):
    for j in range(3):
        a3.text(j, i, cm[i, j], ha='center', va='center', color='white' if cm[i, j] > cm.max() / 2 else 'black')
a3.set_xticks(range(3), [f'said {l}' for l in LABELS], rotation=20); a3.set_yticks(range(3), [f'really {l}' for l in LABELS])
a3.set_title('Right vs wrong')
fig.tight_layout(); fig.savefig(OUT / 'results.png', dpi=130); plt.show()
print('saved to', OUT, ':', sorted(p.name for p in OUT.iterdir()))
''')

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "L4", "provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
out = Path(__file__).with_name("01_train_v2.ipynb")
out.write_text(json.dumps(nb, indent=1))
print("wrote", out)
