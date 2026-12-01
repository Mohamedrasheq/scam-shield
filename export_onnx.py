"""
Convert the released Scam Shield v2.0.0 model to ONNX so it can run in the browser (transformers.js).

Usage:
  .venv/bin/python export_onnx.py

Writes models/scam-shield-v2-onnx/onnx/
  model.onnx            full size (float32)
  model_quantized.onnx  smaller (8-bit weights), what the demo page uses
Then checks both against the PyTorch model on the test split: same label? how close are the scores?
"""

import os

import numpy as np
import onnxruntime as ort
import pandas as pd
import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from text_utils import prepare_v2

REPO, VERSION = "rasheq/scam-shield-distilbert", "v2.0.0"
OUT = "models/scam-shield-v2-onnx/onnx"
FULL, SMALL = f"{OUT}/model.onnx", f"{OUT}/model_quantized.onnx"
MAX_LEN = 256

os.makedirs(OUT, exist_ok=True)
tokenizer = AutoTokenizer.from_pretrained(REPO, revision=VERSION)
model = AutoModelForSequenceClassification.from_pretrained(REPO, revision=VERSION).eval()
labels = [model.config.id2label[i] for i in range(model.config.num_labels)]


class Wrapper(torch.nn.Module):
    """Only input_ids + attention_mask in, logits out (the names transformers.js expects)."""
    def __init__(self, m):
        super().__init__()
        self.m = m

    def forward(self, input_ids, attention_mask):
        return self.m(input_ids=input_ids, attention_mask=attention_mask).logits


# 1. Export (record the model's math steps + weights into one file)
sample = tokenizer(["Hi Mum, I dropped my phone, send me $300 today", "ok see you at 7"],
                   padding=True, return_tensors="pt")
# Older (TorchScript) exporter: the new dynamo one fails on Python 3.14
axes = {0: "batch_size", 1: "sequence_length"}
torch.onnx.export(
    Wrapper(model).eval(), (sample["input_ids"], sample["attention_mask"]), FULL,
    input_names=["input_ids", "attention_mask"], output_names=["logits"],
    dynamic_axes={"input_ids": axes, "attention_mask": axes, "logits": {0: "batch_size"}},
    opset_version=17, dynamo=False,
)
model.eval()   # export can leave the model in training mode (random dropout) -> keep the check fair

# 2. Quantize (store weights as 8-bit numbers -> about 4x smaller: ~268 MB -> ~67 MB)
quantize_dynamic(FULL, SMALL, weight_type=QuantType.QUInt8)
for p in (FULL, SMALL):
    print(f"{p}: {os.path.getsize(p) / 1e6:.1f} MB")

# 3. Check against PyTorch on the test split
texts = [prepare_v2(t) for t in pd.read_csv("data/splits_v2/test.csv")["text"].astype(str)]
sessions = {"full": ort.InferenceSession(FULL), "quantized": ort.InferenceSession(SMALL)}
torch_p, onnx_p = [], {k: [] for k in sessions}
for i in range(0, len(texts), 32):
    enc = tokenizer(texts[i:i + 32], padding=True, truncation=True, max_length=MAX_LEN, return_tensors="pt")
    with torch.no_grad():
        torch_p.append(torch.softmax(model(**enc).logits, -1).numpy())
    feed = {"input_ids": enc["input_ids"].numpy(), "attention_mask": enc["attention_mask"].numpy()}
    for k, s in sessions.items():
        logits = s.run(["logits"], feed)[0]
        e = np.exp(logits - logits.max(-1, keepdims=True))
        onnx_p[k].append(e / e.sum(-1, keepdims=True))

torch_p = np.concatenate(torch_p)
print(f"\nTest messages: {len(texts)}")
for k in sessions:
    p = np.concatenate(onnx_p[k])
    same = (p.argmax(1) == torch_p.argmax(1)).mean()
    diff = np.abs(p - torch_p)
    print(f"{k:10s} same label {same:.2%} | score diff: avg {diff.mean():.4f}, max {diff.max():.4f}")
    moved = np.where(p.argmax(1) != torch_p.argmax(1))[0]
    for j in moved[:10]:
        print(f"   changed: {labels[torch_p[j].argmax()]} -> {labels[p[j].argmax()]} | {texts[j][:90]}")
