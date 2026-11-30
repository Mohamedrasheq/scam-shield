"""
Step 2d, part 2: the gap-fill writing plan.

Splits the planned ~14,300 written messages into assignments of 50 (one output file each) and decides which
writer does each one (claude: automatic sessions; gemini: pasted by hand into Google AI Studio).
Every assignment gets its own mix of English variants and link styles, so the writers don't repeat themselves.

Writes generation/plan.csv and generation/gemini/<id>.txt (ready-to-paste Gemini prompts).
Run: .venv/bin/python generation/make_plan.py
"""

import csv
import random
from pathlib import Path

random.seed(2026)
N = 50
VARIANTS = ["US", "UK", "India", "Nigeria", "Philippines", "Australia", "Singapore", "South Africa", "Kenya",
            "Canada", "Ireland", "Malaysia", "New Zealand", "Ghana", "UAE (expat English)", "Pakistan"]

# (channel, label, family, how many, gemini share, what to write)
PLAN = [
    # ---------------- email
    ("email", "safe", "order_receipt", 600, 100, "genuine order confirmations and receipts from online shops and apps"),
    ("email", "safe", "delivery_update", 400, 0, "genuine shipping / out-for-delivery / delivered emails with tracking"),
    ("email", "safe", "account_security", 500, 100, "genuine sign-in alerts, password-reset emails the user requested, 2FA codes, new-device notices"),
    ("email", "safe", "bank_fintech", 400, 50, "genuine bank / card / payment-app statements, payment received, card transaction alerts"),
    ("email", "safe", "travel_booking", 400, 50, "genuine flight, train, hotel, ride and rental confirmations, check-in reminders, gate changes"),
    ("email", "safe", "subscription_billing", 300, 0, "genuine subscription renewals, invoices, payment-failed notices that point to the official site"),
    ("email", "safe", "newsletter_subscribed", 400, 50, "newsletters the user signed up for: product updates, blogs, community digests, with unsubscribe footer"),
    ("email", "safe", "work_email", 600, 50, "everyday work emails between colleagues, clients and suppliers, including real invoices and meeting notes"),
    ("email", "safe", "personal_email", 200, 0, "personal emails between friends and family, plans, photos, news"),
    ("email", "safe", "appointment_service", 200, 0, "genuine appointment, school, government-service and utility emails"),
    ("email", "spam", "spam", 300, 100, "modern unwanted marketing emails: sales, webinars, SEO / marketing services, crypto newsletters, supplements"),
    ("email", "scam", "business_email", 300, 100, "CEO fraud, fake invoices, change of bank details, payroll diversion, fake purchase orders, fake DocuSign"),
    ("email", "scam", "login_alert", 150, 50, "modern credential phishing: Microsoft 365 / Google / Apple ID / mailbox quota / shared document"),
    ("email", "scam", "tech_support", 150, 0, "fake antivirus renewals, fake Geek Squad / Norton invoices with a phone number, fake security warnings"),
    ("email", "scam", "job_task", 150, 50, "fake job offers, fake recruiters, remote 'assistant' jobs, cheque-deposit jobs"),
    ("email", "scam", "investment_crypto", 150, 0, "fake investment platforms, crypto recovery, fake exchange alerts, wallet / seed phrase phishing"),
    ("email", "scam", "romance_wrong_number", 100, 0, "romance scam emails, fake dating matches, sextortion threats"),
    ("email", "scam", "charity_health", 100, 0, "fake disaster charities, fake health insurance and pharmacy offers that ask for payment details"),
    ("email", "scam", "loan_debt", 100, 0, "fake loans with upfront fees, fake debt relief, fake student-loan forgiveness"),
    ("email", "scam", "advance_fee_refund", 100, 0, "inheritance, unclaimed funds, overpayment refunds, fake tax / bank refunds"),
    ("email", "scam", "delivery", 100, 0, "fake courier / customs-fee emails"),
    ("email", "scam", "subscription", 100, 0, "fake Netflix / Spotify / Amazon Prime / Norton renewals and failed payments"),
    # ---------------- chat
    ("chat", "scam", "job_task", 400, 50, "task scams (likes, reviews, 'prepaid tasks'), fake recruiters on WhatsApp / Telegram"),
    ("chat", "scam", "investment_crypto", 400, 50, "crypto trading groups, 'mentor' investment chats, pig-butchering that starts friendly"),
    ("chat", "scam", "romance_wrong_number", 400, 50, "'wrong number' openers, friendly strangers, dating-app chats moving to money, sextortion"),
    ("chat", "scam", "family_impersonation", 300, 50, "'Hi Mum, new number', friend's hacked account asking to borrow money or a code"),
    ("chat", "scam", "marketplace_shopping", 400, 50, "fake buyers / sellers on marketplace apps: overpayment, fake courier links, deposit for rentals, fake tickets"),
    ("chat", "scam", "otp_theft", 300, 50, "'I sent you a code by mistake, please send it back', fake support asking for the verification code"),
    ("chat", "scam", "prize_lottery", 150, 0, "fake giveaways and prize claims in DMs"),
    ("chat", "scam", "tech_support", 150, 50, "fake platform support (Meta, WhatsApp, Telegram, bank) contacting users"),
    ("chat", "scam", "loan_debt", 150, 0, "instant-loan scams with upfront fees, loan-app threats"),
    ("chat", "scam", "advance_fee_refund", 150, 0, "refund scams, 'sent money to you by mistake', fake compensation"),
    ("chat", "scam", "police_legal", 100, 0, "fake police / customs / court officers threatening arrest, 'digital arrest' video-call setups"),
    ("chat", "scam", "charity_health", 100, 0, "fake donation appeals and medical emergencies in groups"),
    ("chat", "safe", "friends", 300, 50, "casual chats between friends: plans, jokes, links to real sites, sharing photos"),
    ("chat", "safe", "family", 300, 50, "family chats, including genuine money talk (rent split, gift) and new-number messages that are real"),
    ("chat", "safe", "work_group", 250, 50, "work group chats: shifts, meetings, files, deadlines"),
    ("chat", "safe", "marketplace_genuine", 250, 50, "genuine marketplace buyer / seller chats: price, pickup, condition, paying in person"),
    ("chat", "safe", "customer_support_genuine", 200, 0, "genuine customer support chats in official apps that never ask for codes or passwords"),
    ("chat", "safe", "community_groups", 200, 0, "neighbourhood, school, club and hobby group messages"),
    ("chat", "spam", "spam", 500, 50, "channel / group promos: shops, courses, betting, followers-for-sale, open adverts"),
    # ---------------- sms
    ("sms", "spam", "spam", 1500, 50, "promotional SMS: retail sales, betting / casino with opt-out, loan adverts, dating, telecom offers, property events"),
    ("sms", "scam", "otp_theft", 200, 50, "texts asking the reader to forward / read out a code, SIM-swap and call-forwarding tricks"),
    ("sms", "scam", "police_legal", 200, 50, "fake police / court / arrest warrant / 'digital arrest' / debt-collector threats"),
    ("sms", "scam", "toll_fine", 150, 0, "fake unpaid toll, parking and traffic fine texts"),
    ("sms", "scam", "loan_debt", 150, 0, "instant-loan approvals with fees, debt-relief and loan-app texts"),
    ("sms", "scam", "charity_health", 100, 0, "fake charity, health insurance, pharmacy and vaccine texts"),
    ("sms", "scam", "tech_support", 100, 0, "fake virus / account-hacked texts with a callback number"),
    ("sms", "scam", "subscription", 100, 0, "fake subscription-expired and failed-payment texts"),
    ("sms", "safe", "otp_code", 300, 0, "genuine one-time codes and verification texts from real services (see the services list)"),
    ("sms", "safe", "bank_alert", 200, 0, "genuine bank transaction / balance / card alerts that only advise calling the number on the card"),
    ("sms", "safe", "delivery", 200, 0, "genuine delivery updates with official tracking links"),
    ("sms", "safe", "account_security", 150, 0, "genuine new-sign-in / password-changed / device-added texts"),
    ("sms", "safe", "bills_appointments", 150, 0, "genuine bill-due, appointment, prescription-ready and school texts"),
]

services = [r["Name"] for r in csv.DictReader(open("generation/services.csv"))]
guide = Path("generation/writing_guide.md").read_text()
rows, gem_n = [], 0
for channel, label, family, total, gemini, brief in PLAN:
    chunks = total // N
    gem_chunks = gemini // N
    for k in range(chunks):
        writer = "gemini" if k < gem_chunks else "claude"
        aid = f"{channel}_{label}_{family}_{k + 1:02d}"
        variants = ", ".join(random.sample(VARIANTS, 4))
        extra = ""
        if family in ("otp_code", "account_security") and label == "safe":
            extra = "Use these real services (and others like them): " + ", ".join(random.sample(services, 12)) + "."
        rows.append({"id": aid, "writer": writer, "channel": channel, "label": label, "family": family, "n": N,
                     "brief": brief, "variants": variants, "extra": extra})
        if writer == "gemini":
            gem_n += 1
            Path(f"generation/gemini/{aid}.txt").write_text(
                f"{guide}\n\n## Your assignment\n\n- channel: {channel}\n- label: {label}\n- family: {family}\n"
                f"- write: {N} messages\n- what: {brief}\n- English variants to spread across: {variants}\n"
                + (f"- {extra}\n" if extra else "")
                + f"\nReply with exactly {N} JSONL lines and nothing else.\n")
with open("generation/plan.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
claude_n = sum(r["writer"] == "claude" for r in rows)
print(f"{len(rows)} assignments x {N} = {len(rows) * N:,} messages | claude {claude_n} ({claude_n * N:,}) | "
      f"gemini {gem_n} ({gem_n * N:,}) -> generation/plan.csv, generation/gemini/")
