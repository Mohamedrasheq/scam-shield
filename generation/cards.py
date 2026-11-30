"""
Message cards: one small spec per message, so Gemini can't fall back on one template.

Each card fixes the situation, country, tone, length, layout, link style and a date, and marks about 30% as
hard cases. Cards are built from a fixed seed per assignment and part, so the same part always gets the same cards.
"""

import random
import re

# ------------------------------------------------------------------ situations per (label, family)
S = {
    # ---------------- safe
    ("safe", "subscription_billing"): [
        "streaming service renewal receipt (video or music)", "software / SaaS annual plan invoice for a freelancer",
        "gym or fitness app membership renewal", "cloud storage plan payment failed, update card in the app",
        "news or magazine digital subscription renewing next week", "free trial ending, plan starts tomorrow",
        "price change notice for an existing plan", "family plan member added, new monthly total",
        "VPN or password manager yearly renewal", "meal-kit or coffee subscription box charge",
        "domain name and web hosting renewal", "subscription cancelled as requested, access until end of period"],
    ("safe", "order_receipt"): [
        "online shop order confirmed", "grocery delivery receipt with substitutions", "food delivery receipt",
        "app store / game purchase receipt", "click-and-collect order ready", "marketplace seller's own receipt",
        "partial refund on an order", "pre-order confirmed with release date", "digital ticket purchase",
        "small local business invoice by email"],
    ("safe", "travel_booking"): [
        "flight booking confirmation", "online check-in open", "gate change notice", "hotel booking confirmed",
        "train ticket e-ticket", "ride-hailing trip receipt", "car rental pickup details", "bus ticket booking",
        "booking cancelled by the user, refund note", "visa / travel insurance policy document ready"],
    ("safe", "bank_fintech"): [
        "monthly statement ready", "payment received from a friend", "card transaction alert", "bill paid",
        "interest credited", "standing order set up", "investment app order executed", "wallet top-up",
        "international transfer sent", "card replacement dispatched"],
    ("safe", "delivery_update"): [
        "shipped with tracking", "out for delivery", "delivered with photo", "delayed by weather", "held at pickup point",
        "customs cleared (no fee)", "return label created", "split shipment, second box later"],
    ("safe", "newsletter_subscribed"): [
        "product update from an app the user uses (new features)", "recipe newsletter with 2-3 dishes",
        "running / fitness club weekly email", "independent blogger's personal monthly letter",
        "online course platform: new lessons this week", "local events roundup for the user's city",
        "open-source project release notes digest", "bookshop or library new arrivals",
        "travel deals newsletter the user opted into", "parenting or school community digest",
        "personal finance tips newsletter", "gaming community patch notes and tournament news"],
    ("safe", "work_email"): [
        "colleague asking to move a meeting", "supplier sending a real invoice with PO number",
        "manager sharing minutes and action items", "client giving feedback on a draft",
        "HR reminder about leave forms or payroll date", "IT notice about planned maintenance window",
        "new joiner introduction to the team", "quote request to a vendor", "follow-up after a sales call",
        "reply in a thread: 'see attached, let me know'", "facilities: office closed on public holiday",
        "short one-line reply between colleagues"],
    ("safe", "personal_email"): [
        "trip planning with friends", "family news and photos from a holiday", "wedding or birthday invite details",
        "sharing a recipe with a relative", "old friend reconnecting", "neighbour about a shared fence or parcel",
        "parent asking adult child about a visit", "splitting costs after a group dinner (no payment link)",
        "condolence or congratulations note", "sending a house-sitting checklist"],
    ("safe", "appointment_service"): [
        "dentist or doctor appointment reminder", "school parent-teacher meeting notice", "car service booking confirmed",
        "passport or licence appointment slot confirmed", "council rubbish collection change", "vet vaccination reminder",
        "utility meter reading visit", "salon booking with cancellation policy", "library book due reminder",
        "pharmacy prescription ready for pickup"],
    ("safe", "otp_code"): [
        "login code from an app", "code to confirm a payment", "verification code for a new account",
        "code to change phone number", "2-step code with 'don't share' warning", "code for a delivery handover",
        "code to reset password the user asked for", "voice or WhatsApp code alternative"],
    ("safe", "bank_alert"): [
        "card purchase alert", "salary credited", "low balance warning", "large transfer sent",
        "standing order paid", "card blocked after wrong PIN, call number on the back of card",
        "international transaction alert", "monthly statement ready in app", "loan EMI debited",
        "cheque cleared"],
    ("safe", "delivery"): [
        "out for delivery today", "delivered to a safe place with photo", "parcel at pickup point with collection code",
        "delivery rescheduled by the user", "driver on the way, live tracking link", "missed delivery, will retry tomorrow",
        "food delivery arriving", "return received and refund started"],
    ("safe", "account_security"): [
        "new sign-in from a new device", "password changed", "new device added to account", "email address updated",
        "recovery phone number changed", "login from a new city", "2-step verification turned on",
        "app password created"],
    ("safe", "bills_appointments"): [
        "electricity or water bill due", "phone bill ready", "appointment tomorrow", "prescription ready",
        "school event or closure", "rent reminder from property manager", "insurance renewal due",
        "car registration due"],
    ("safe", "friends"): [
        "planning a weekend outing", "sharing a meme or video link", "asking to borrow a book or charger",
        "football / cricket match banter", "birthday surprise planning", "late-night chat about a series",
        "sharing photos from a trip", "asking for a restaurant recommendation", "splitting a cab fare",
        "checking in after an exam"],
    ("safe", "family"): [
        "what to cook for dinner", "parent asking if you reached home", "sibling asking for rent share (known context)",
        "grandparent voice-note style message", "family member with a genuinely new number who explains and calls",
        "festival / holiday plans", "kid needs pickup from school", "sending money for a gift that was discussed",
        "family group photo share", "medicine reminder for an elderly parent"],
    ("safe", "work_group"): [
        "shift swap request", "meeting moved", "file shared on the company drive", "deadline reminder",
        "client visit tomorrow", "lunch order for the team", "someone running late", "congratulating a colleague",
        "server down, team is on it", "weekly report reminder"],
    ("safe", "marketplace_genuine"): [
        "asking if an item is still available", "negotiating price politely", "arranging pickup time and place",
        "asking about condition and photos", "paying cash on pickup", "seller sharing exact address for collection",
        "buyer cancelling politely", "follow-up after a smooth sale"],
    ("safe", "customer_support_genuine"): [
        "order delay explained by support", "refund processed confirmation", "help with app settings",
        "support asking for order number (not codes or passwords)", "fixing a wrong address",
        "warranty claim steps", "subscription cancellation help", "support closing the ticket"],
    ("safe", "community_groups"): [
        "neighbourhood lost cat", "school parents group: uniform sale", "residents' meeting notice",
        "hobby club meetup", "religious community event", "power cut update from neighbours",
        "sports club fixtures", "volunteer clean-up day"],
    # ---------------- spam
    ("spam", "spam"): [
        "retail flash sale", "betting / casino promo with opt-out", "loan advert from a lender (open, no fee upfront)",
        "telecom data bundle offer", "property launch event", "online course / webinar promo",
        "restaurant or food delivery discount", "fashion new collection", "SEO / marketing agency cold pitch",
        "supplement or beauty product promo", "followers-for-sale advert", "dating site promo with opt-out",
        "crypto newsletter promo", "furniture clearance", "car dealer offer"],
    # ---------------- scam
    ("scam", "business_email"): [
        "CEO asks finance to pay an urgent invoice today", "supplier says bank details changed",
        "fake overdue invoice with payment link", "employee asks HR to change salary account",
        "fake purchase order with a link to 'view PO'", "fake DocuSign / e-signature request",
        "lawyer says confidential acquisition, wire funds", "boss asks for gift cards for clients",
        "fake 'remittance advice' attachment link", "vendor statement 'please settle balance' to new account"],
    ("scam", "login_alert"): [
        "mailbox storage full, verify to keep receiving", "Microsoft 365 password expires today",
        "shared document waiting, sign in to view", "unusual sign-in, confirm it was you",
        "account will be suspended, verify identity", "voicemail received, log in to listen",
        "Apple ID locked", "Google security alert with fake link"],
    ("scam", "tech_support"): [
        "fake antivirus auto-renewal invoice, call to cancel", "fake Geek Squad charge", "computer infected warning",
        "fake refund for cancelled service, call support", "fake Microsoft support ticket", "PayPal charge for software"],
    ("scam", "job_task"): [
        "remote job: like videos for daily pay", "rate products / write reviews for commission", "prepaid task: deposit to unlock higher pay",
        "fake recruiter from a known company", "part-time assistant who receives cheques", "data entry with registration fee",
        "hotel booking 'tasks'", "job offer after no interview"],
    ("scam", "investment_crypto"): [
        "crypto trading group with mentor", "guaranteed returns platform", "crypto recovery service",
        "fake exchange: withdraw needs tax fee", "wallet security update asks for seed phrase",
        "friendly stranger shares investing success", "AI trading bot", "gold / forex signals with VIP fee"],
    ("scam", "romance_wrong_number"): [
        "'wrong number' then friendly chat", "stranger compliments profile photo", "dating match moves to WhatsApp",
        "overseas soldier / engineer romance", "lonely widow / widower", "sextortion threat with fake video",
        "gift package stuck at customs", "asks for help with a medical bill"],
    ("scam", "family_impersonation"): [
        "'Hi Mum, new number', needs money for a bill", "friend's hacked account asks to borrow",
        "son / daughter phone broken, urgent payment", "relative in trouble abroad", "friend asks for the code just sent",
        "cousin asks to buy gift cards"],
    ("scam", "marketplace_shopping"): [
        "buyer overpays and asks for refund", "buyer sends fake courier link to 'receive payment'",
        "rental deposit before viewing", "fake concert tickets", "seller asks for advance shipping fee",
        "fake escrow service", "pet sale with transport fee", "phone sold below price, pay first"],
    ("scam", "otp_theft"): [
        "'I sent you a code by mistake, send it back'", "fake support asks for verification code",
        "fake bank asks to read out OTP to stop fraud", "SIM swap: reply with code to keep number",
        "call-forwarding code trick", "WhatsApp account verify code request from a 'friend'"],
    ("scam", "prize_lottery"): [
        "you won a giveaway, pay shipping", "lottery winnings need a release fee", "brand anniversary gift claim link",
        "influencer giveaway DM", "survey reward claim", "lucky draw with processing fee"],
    ("scam", "police_legal"): [
        "fake police: parcel with illegal items", "'digital arrest' video call", "arrest warrant unless fine paid",
        "court summons with payment link", "customs officer threatens case", "debt collector threats"],
    ("scam", "toll_fine"): [
        "unpaid toll, pay now", "parking fine with late fee", "speeding fine link", "toll account suspended",
        "vehicle registration fine", "congestion charge penalty"],
    ("scam", "loan_debt"): [
        "instant loan approved, pay processing fee", "debt relief program, upfront fee", "loan app threats to contacts",
        "student loan forgiveness application fee", "pre-approved credit, verify card", "low-interest loan, insurance fee first"],
    ("scam", "charity_health"): [
        "disaster relief donation link", "child medical emergency appeal", "cheap medicines online, card details",
        "health insurance refund", "vaccine booking fee", "fake hospital fundraiser"],
    ("scam", "tech_support"): [
        "virus found, call this number", "account hacked, call support", "fake Microsoft refund",
        "device subscription renewal charge"],
    ("scam", "subscription"): [
        "Netflix payment failed, update card", "Spotify account suspended", "Amazon Prime renewal charge, call to cancel",
        "antivirus auto-renewal", "Disney+ / streaming membership expired", "cloud storage full, pay to keep photos"],
    ("scam", "advance_fee_refund"): [
        "inheritance from a distant relative", "unclaimed funds release fee", "overpayment refund request",
        "tax refund, enter card details", "'I sent you money by mistake, send it back'", "compensation for a past scam"],
    ("scam", "delivery"): [
        "customs fee to release parcel", "address incomplete, update and pay", "redelivery fee", "parcel on hold, confirm details"],
}

TONES = ["formal", "friendly", "short and robotic", "rushed", "warm and chatty", "polite but firm", "casual",
         "broken English", "very professional", "excited", "worried", "dry and matter-of-fact"]
LENGTHS = ["short", "short", "short", "medium", "medium", "medium", "medium", "medium", "long", "long"]   # 30/50/20
LAYOUT = {
    "email": ["plain paragraphs", "one short paragraph, no greeting", "table of items / key details",
              "bullet points", "the sender replying in a thread (Re: ...), quoting the reader's earlier question", "mobile-app style with headings",
              "plain text, no sign-off", "letter style with full sign-off and footer", "two-line note",
              "numbered steps"],
    "sms": ["plain sentence", "sender prefix like 'Brand:'", "with an emoji or two", "abbreviations (u, pls, txt)",
            "ALL CAPS for one or two words", "two short sentences", "no punctuation", "very short (under 12 words)"],
    "chat": ["single message", "single message with emoji", "2-line exchange", "3-4 line exchange",
             "5-6 line exchange", "voice-note style text (rambling)", "one long message", "short replies, typos"],
}
LINKS = {
    "safe": ["no link", "no link", "official domain of the brand", "official domain of the brand", "tells the reader to open the official app"],
    "spam": ["no link", "official domain of the brand", "short link (bit.ly etc.)", "official domain with opt-out text"],
    "scam": ["look-alike domain", "unrelated cheap domain (.top, .xyz, .shop)", "short link (bit.ly etc.)", "no link, asks to reply or call",
             "no link, asks to reply or call", "real-looking domain with an extra word (brand-secure-login.com)"],
}
HARD = {
    "safe": "HARD CASE: genuine but looks a bit alarming (urgent words, a deadline, a code or a warning); still never asks to click a link to log in, verify or pay",
    "spam": "HARD CASE: promo that feels personal, like it's from a friend",
    "scam": "HARD CASE: calm, polite and professional, no spelling mistakes",
}


def cards(a, part, n=25):
    """n cards for assignment `a` (a plan.csv row), part 1 or 2."""
    rng = random.Random(f"{a['id']}#{part}")
    sits = S.get((a["label"], a["family"])) or [a["brief"]]
    pool = sits * (n // len(sits) + 1)
    rng.shuffle(pool)
    countries = [c.strip() for c in a["variants"].split(",")]
    lengths = LENGTHS * 3
    rng.shuffle(lengths)
    out = []
    for k in range(n):
        y = rng.choice([2025, 2026])
        date = f"{rng.randint(1, 28)} {rng.choice(['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'])} {y}"
        layouts = LAYOUT[a["channel"]]
        if lengths[k] == "long":                                   # no "two-line note" for a long message
            layouts = [l for l in layouts if not re.search(r"two-line|very short|short", l)]
        bits = [pool[k], countries[k % len(countries)], "sender's tone: " + rng.choice(TONES), lengths[k],
                rng.choice(layouts), rng.choice(LINKS[a["label"]]), f"happens around {date} (don't add a Date: line)"]
        if rng.random() < 0.3:
            bits.append(HARD[a["label"]])
        out.append(f"{k + 1}. " + " | ".join(bits))
    return out
