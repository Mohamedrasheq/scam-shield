# Labelling guide: scam-shield v2 teacher re-check

You are checking messages for an English scam detector. For each message, decide **one label** and,
for scams, **one family**. Judge from the text alone, as a careful person who receives it would.

## Labels

| Label | Meaning | Examples |
|---|---|---|
| `scam` | tries to trick the reader into giving money, codes, passwords, personal data, or into clicking / calling / installing something harmful | fake bank alert with a link, "pay the customs fee", "Hi Mum, new number, send money", fake job paying for likes, "send me the code you received" |
| `spam` | unwanted marketing or bulk promotion that is **not** trying to steal: it sells something real-looking, openly | shop sale, casino / betting promo with opt-out, loan advert, dating promo, unwanted newsletter, political campaign blast |
| `safe` | a genuine personal, work or service message | real OTP you requested ("don't share this code"), real delivery or bank transaction alert, appointment reminder, receipt, chat with a friend, fraud-warning from a bank |
| `unclear` | the text alone isn't enough to decide, it's broken / not English, or it isn't a message at all | "The item has been shipped", a lone link, half a sentence, garbled translation |

**Rules**
1. **Scam beats spam:** a promo that asks for card details, an upfront fee, a login, or points to a fake brand site is `scam`.
2. **Gambling / casino / betting:** `spam` if it's an open promotion; `scam` if it pretends you already won, asks for a fee, or fakes a known brand.
3. **Genuine notifications are `safe`** even if they contain a link, a code or urgency, as long as nothing asks you to give a code, pay, or log in through an odd link.
4. **A lookalike or unrelated domain** for a known brand (e.g. `usps-redeliver.top`, `paypal-secure-check.com`) means `scam`.
5. **Placeholders are normal:** `<URL>`, `<PHONE_NUMBER>`, `<EMAIL_ADDRESS>`, `<NUMBER>` replace hidden details. Don't treat them as suspicious by themselves.
6. **Machine translations** can sound odd. Judge the intent, not the grammar.
7. If you would hesitate between two labels for more than a moment, use `unclear`. Don't guess.
8. **Awareness messages** from banks, regulators or police ("we will never ask for your PIN", "beware of fraud",
   "complain to the ombudsman") are `safe`.
9. **Flirty or friendly messages from strangers** that invite a chat or contact are `scam` (`romance_wrong_number`);
   openly advertised adult or dating services with an opt-out are `spam`.
10. **Fragments left by masking** (e.g. "is your verification code valid for .") are `unclear` unless the intent is still obvious.

## Scam families (only for `scam`)

| Family | What it covers |
|---|---|
| `bank_account` | bank / card / wallet / payment-app account blocked, verify, KYC, suspicious transaction |
| `login_alert` | password reset, sign-in alert, mailbox full / expiring, account suspended (email, social, cloud, IT) |
| `otp_theft` | asks the reader to send or read out a code / PIN; SIM swap; call forwarding |
| `delivery` | parcel held, redelivery fee, customs fee, address update |
| `government_tax` | tax refund / debt, benefits, grants, pension, ID / licence renewal, census, jury duty |
| `police_legal` | police / court / arrest threats, "digital arrest", extortion, debt collector threats |
| `toll_fine` | unpaid toll, traffic or parking fine |
| `utility_telecom` | electricity / water / gas cut-off, phone or internet bill, mobile operator points |
| `subscription` | streaming / software / service subscription expired, auto-renewal, failed payment |
| `prize_lottery` | you won, lottery, rewards points, survey gifts, giveaways |
| `job_task` | fake job offers, paid tasks (likes, reviews), money mule |
| `investment_crypto` | investment groups, crypto trading, pig-butchering, wallet / seed phrase phishing |
| `romance_wrong_number` | romance, "wrong number" openers, friendly strangers, sextortion |
| `family_impersonation` | "Hi Mum / Dad, new number", friend or relative in trouble, group impersonation |
| `business_email` | CEO fraud, fake invoice, change of bank details, payroll diversion, purchase orders |
| `tech_support` | virus warnings, fake support, remote access, callback scams, malicious app / file |
| `marketplace_shopping` | fake shop, marketplace buyer / seller, rental, tickets, travel / booking, fake order alerts |
| `loan_debt` | loan with upfront fee, debt relief, loan apps |
| `charity_health` | fake charity / disaster appeals, health, pharmacy, insurance, school fees, scholarships |
| `advance_fee_refund` | inheritance, 419, overpayment, refund / recovery, mistaken payment, fake cheques |
| `other` | a clear scam that fits none of the above |

## Output

For every input row, write **one JSON object per line** (JSONL), in the same order as the input:

```json
{"id": "3f9a1c2b7d10", "label": "scam", "family": "delivery", "confidence": "high", "note": "fake customs fee link"}
```

- `id`: copied exactly from the input
- `label`: `scam`, `spam`, `safe` or `unclear`
- `family`: one of the families above for `scam`; `""` for the other labels
- `confidence`: `high` or `low`
- `note`: up to 10 words on why (especially when you change the current label)

Every input row needs exactly one output line. Don't skip rows, don't add rows, don't change the text.
