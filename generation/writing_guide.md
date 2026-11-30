# Writing guide: scam-shield v2 gap-fill messages

You write realistic **English** messages for training a scam detector. Each assignment tells you the
**channel** (sms, chat or email), the **label** (scam, spam or safe), the **type** and how many to write.
Real people will never see these; they're training data, so make them as realistic and varied as real messages.

## Labels

- **scam:** tries to trick the reader into giving money, codes, passwords or personal data, or into clicking,
  calling or installing something harmful.
- **spam:** unwanted marketing or bulk promotion that is open about selling something. It doesn't try to steal.
- **safe:** a genuine personal, work or service message, including real notifications that look a bit like
  scams (a code you asked for, a real bank alert, a real delivery update with a link).

## Channels

- **sms:** 1-3 sentences, often a short sender prefix ("Amazon:", "HSBC:"), sometimes a link or phone number.
- **chat:** WhatsApp, Telegram, Instagram / Facebook DMs, marketplace app chats. Write **one message** or a
  **short exchange of 2-6 lines** (e.g. `Buyer: ...` / `Seller: ...`), casual, emoji allowed.
- **email:** a `Subject:` line, then the body (40-250 words). Greeting, body, sign-off and sometimes a footer.

## Make every message different

- **No templates.** Don't reuse the same sentence pattern with names or amounts swapped. Vary structure,
  opening, length, tone and the exact ask.
- **Length:** mix very short, medium and long (within the channel limits).
- **Style:** formal, casual, broken English, ALL CAPS shouting, typos, emoji, abbreviations ("u", "pls", "asap").
- **English variants:** spread across the variants the assignment lists (US, UK, India, Nigeria, Philippines,
  Australia, Singapore, South Africa, Kenya, Canada, Ireland, Malaysia...), with local currency and services.
- **Links** (when the type fits): mix no link, a real official domain (e.g. `amazon.com/orders`), a fake
  look-alike (e.g. `amaz0n-orders-verify.com`, `royalmail-redelivery.top`), and short links (`bit.ly/...`).
  **Safe messages use real official domains; scams use look-alikes or unrelated domains**, but not always.
- **Brands:** real brands appear in **both** safe and scam messages (scams impersonate them). Never let a
  brand name alone decide the label.
- **Details:** invented names, invented phone numbers, order numbers, amounts and dates. No real people.
- **Safe look-alikes:** genuine notifications may contain urgency, links, codes and "don't share" warnings.
  What makes them safe: nothing asks you to send a code, pay through an odd link, or log in somewhere odd.

## Output format

One JSON object per line (JSONL), nothing else, no numbering, no code fences:

```
{"text": "Royal Mail: Your parcel couldn't be delivered. Pay the £1.45 redelivery fee: royalmail-redelivery.top/pay", "label": "scam", "family": "delivery", "channel": "sms"}
```

- `text`: the full message. Use `\n` for line breaks inside chats and emails.
- `label`, `family`, `channel`: copied exactly from the assignment.
- Write exactly the number of messages the assignment asks for.
