// Load the ONNX model with transformers.js and classify one cleaned message.
// Long messages are cut like Python's tokenizer(truncation=True, max_length=256):
// keep the first 255 tokens and put [SEP] back at the end (transformers.js drops it).

export const MAX_LEN = 256;
export const ORDER = ["safe", "spam", "scam"];

export async function loadModel(tf, repo, options = {}) {
  const tokenizer = await tf.AutoTokenizer.from_pretrained(repo, options);
  const model = await tf.AutoModelForSequenceClassification.from_pretrained(repo, { dtype: "q8", ...options });
  return { tf, tokenizer, model };
}

export async function classify({ tf, tokenizer, model }, cleaned) {
  let ids = Array.from(tokenizer(cleaned).input_ids.data, Number);
  if (ids.length > MAX_LEN) ids = [...ids.slice(0, MAX_LEN - 1), tokenizer.sep_token_id];
  const shape = [1, ids.length];
  const input_ids = new tf.Tensor("int64", BigInt64Array.from(ids, BigInt), shape);
  const attention_mask = new tf.Tensor("int64", new BigInt64Array(ids.length).fill(1n), shape);
  const logits = Array.from((await model({ input_ids, attention_mask })).logits.data);
  const top = Math.max(...logits);
  const exp = logits.map((v) => Math.exp(v - top));
  const sum = exp.reduce((a, b) => a + b, 0);
  const id2label = model.config.id2label;
  return { ids, scores: Object.fromEntries(exp.map((v, i) => [id2label[i], v / sum])) };
}
