---
title: Scam Shield
emoji: 🛡️
colorFrom: red
colorTo: green
sdk: static
app_file: index.html
pinned: false
license: apache-2.0
short_description: Is this message a scam, spam or safe?
models:
  - rasheq/scam-shield-distilbert
datasets:
  - rasheq/scam-shield-sms
tags:
  - scam-detection
  - spam-detection
  - phishing
  - text-classification
---

# Scam Shield

Paste an SMS, chat message or email and see if it looks like a **scam**, **spam** or **safe**.

- Model: [rasheq/scam-shield-distilbert](https://huggingface.co/rasheq/scam-shield-distilbert) (v2.0.0)
- Dataset: [rasheq/scam-shield-sms](https://huggingface.co/datasets/rasheq/scam-shield-sms)
- Code: [github.com/Mohamedrasheq/scam-shield](https://github.com/Mohamedrasheq/scam-shield)

Runs fully in your browser with [transformers.js](https://github.com/huggingface/transformers.js) and the 8-bit ONNX version of the model (about 67 MB, downloaded once). Your message never leaves your device.

English only. A helper, not a guarantee.
