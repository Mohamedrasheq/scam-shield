"""
v2: clean and combine every source into ONE file with 3 labels (safe / spam / scam).

Sources (raw files are never modified):
  real    IMC 2025 smishing reports      English rows + English translations of other languages; 'spam' kept as spam
  real    Mishra & Soni SMS              ham -> safe, smishing -> scam, spam -> spam
  real    NCSU "On SMS Phishing Tactics" phishing SMS from public gateways (MIT), 1-3 per campaign template
  real    Nazario phishing corpus        phishing emails 2015-2025 (CC BY 4.0), subject + body
  written synthetic_safe, synthetic_v2   our earlier written safe / hard-case messages

Steps:
  1. Load        each source -> text, label, source, channel (sms/chat/email), origin (real/translated/written), family
  2. English     keep English only (IMC: its language field; others: a simple English check)
  3. Fix + mask  repair text; mask phones, emails, long numbers; KEEP link domains (v2),
                 but turn ~30% of known links into <URL> in every label, because IMC links are always <URL>
                 (so <URL> alone can't become a "scam" shortcut). Nazario: remove the collector's name/domain.
  4. Junk        drop messages with fewer than 3 real words
  5. Labels      IMC hand-review list + IMC rows that are clearly real messages (same rules as v1)
  6. Dupes       exact, same-pattern, same-template (random endings stripped, max 3 per template),
                 then near-duplicates (90%+ similar). Patterns with two different labels are dropped.
  7. Families    118 old scam types -> ~20 families; safe and spam types
  8. Review flag rows the AI teacher should re-check (step 2c)
  9. Save        data/processed/clean_v2.csv + data/processed/clean_v2_report.txt

Run: .venv/bin/python clean_data_v2.py
"""

import html
import mailbox
import random
import re
from collections import Counter
from pathlib import Path

import pandas as pd

from text_utils import fix_text, mask_v2

random.seed(42)
RAW, CAND = Path("data/raw"), Path("data/candidates")
OUT = Path("data/processed/clean_v2.csv")
REPORT = Path("data/processed/clean_v2_report.txt")
MIN_BARE_SHARE = 0.20          # at least this share of links is shown as <URL> in every label
MAX_PER_TEMPLATE = 3
MAX_EMAIL_CHARS = 4000         # ~512 tokens is about 2,000-2,500 characters; keep a little extra
lines = []


def log(step, msg):
    line = f"[{step}] {msg}"
    print(line, flush=True)
    lines.append(line)


EN_WORDS = set("the to you your a is for and of on in we has been please this be are with have now an it will our "
               "at as by if from or not can verify account click here".split())


def english(t):
    letters = [c for c in t if c.isalpha()]
    if not letters or sum(c.isascii() for c in letters) / len(letters) < 0.97:
        return False
    words = re.findall(r"[a-z']+", t.lower())
    return len(words) >= 4 and sum(w in EN_WORDS for w in words) / len(words) >= 0.12


def rows(texts, label, source, channel, origin, family):
    return pd.DataFrame({"text": list(texts), "label": label, "source": source, "channel": channel,
                         "origin": origin, "family": family})


# ---------------------------------------------------------------- 1-2. load + English
parts = []

imc = pd.read_csv(RAW / "imc2025/final_dataset_output.csv", keep_default_na=False)
typ = imc["scam_type"].str.lower().str.strip()
lab = typ.map(lambda t: "spam" if t == "spam" else "scam")
en = imc["language"] == "English"
parts.append(pd.DataFrame({"text": imc.loc[en, "text"], "label": lab[en], "source": "imc2025", "channel": "sms",
                           "origin": "real", "family": typ[en]}))
tr = ~en & imc["translation"].map(english)
parts.append(pd.DataFrame({"text": imc.loc[tr, "translation"], "label": lab[tr], "source": "imc2025_translated",
                           "channel": "sms", "origin": "translated", "family": typ[tr]}))
log("1 load", f"IMC: {en.sum():,} English + {tr.sum():,} English translations (of {len(imc):,})")

ms = pd.read_csv(RAW / "mishra_soni/Dataset_5971.csv", encoding="latin-1", keep_default_na=False)
ml = ms["LABEL"].str.lower().map({"ham": "safe", "smishing": "scam", "spam": "spam"})
parts.append(pd.DataFrame({"text": ms["TEXT"], "label": ml, "source": "mishra_soni", "channel": "sms",
                           "origin": "real", "family": ml.map({"safe": "personal", "scam": "unknown", "spam": "spam"})}))
log("1 load", f"Mishra & Soni: {len(ms):,} ({ml.value_counts().to_dict()})")

syn = pd.read_csv(RAW / "synthetic_safe/safe_service_messages.csv", keep_default_na=False)
parts.append(rows(syn["text"], "safe", "synthetic_safe", "sms", "written", syn["category"]))
syn2 = pd.read_csv(RAW / "synthetic_v2/messages.csv", keep_default_na=False)
ch2 = syn2["category"].map(lambda c: "chat" if c.startswith("chat_") else "sms")
parts.append(pd.DataFrame({"text": syn2["text"], "label": syn2["label"].str.lower().str.strip(),
                           "source": "synthetic_v2", "channel": ch2, "origin": "written", "family": syn2["category"]}))
log("1 load", f"written: synthetic_safe {len(syn):,} + synthetic_v2 {len(syn2):,}")

import csv                                              # the NCSU file has an unnamed extra column: read it with csv
with open(CAND / "ncsu/phishing_messages.csv", encoding="utf-8", errors="replace") as f:
    ncsu = [r["message"] or "" for r in csv.DictReader(f)]
nt = [t for t in ncsu if english(t)]
parts.append(rows(nt, "scam", "ncsu", "sms", "real", "unknown"))
log("1 load", f"NCSU: {len(nt):,} English of {len(ncsu):,}")


def email_body(m):
    for p in (m.walk() if m.is_multipart() else [m]):
        if p.get_content_type() not in ("text/plain", "text/html"):
            continue
        try:
            t = (p.get_payload(decode=True) or b"").decode(p.get_content_charset() or "utf-8", "replace")
        except (LookupError, ValueError):
            continue
        if p.get_content_type() == "text/html":
            t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
            t = re.sub(r"(?s)<a\s[^>]*href=[\"']([^\"']+)[\"'][^>]*>", r" \1 ", t)   # keep link targets
            t = html.unescape(re.sub(r"(?s)<[^>]+>", " ", t))
        if len(t.strip()) > 40:
            return t
    return ""


naz = []
for y in range(2015, 2026):
    for m in mailbox.mbox(CAND / f"nazario/phishing-{y}"):
        subj = str(m.get("Subject", "") or "")
        t = re.sub(r"\s+", " ", f"{subj}\n{email_body(m)}").strip()[:MAX_EMAIL_CHARS]
        # the collector's own address, domain and name appear in most emails: remove them
        t = re.sub(r"(?i)\bjose(@|\s*at\s*)monkey\.org\b", "<EMAIL_ADDRESS>", t)
        t = re.sub(r"(?i)\b(?:\w+\.)*monkey\.org\b", "", t)
        t = re.sub(r"(?i)\bjose\b|\bnazario\b", "", t)
        if english(t):
            naz.append(t)
parts.append(rows(naz, "scam", "nazario", "email", "real", "unknown"))
log("1 load", f"Nazario: {len(naz):,} English phishing emails (2015-2025)")

df = pd.concat(parts, ignore_index=True)
df["text"] = df["text"].astype(str)
df["family"] = df["family"].astype(str).str.lower().str.strip()
log("1 load", f"combined {len(df):,} | " + ", ".join(f"{k} {v:,}" for k, v in df["label"].value_counts().items()))

# ---------------------------------------------------------------- 3. fix + mask (keep domains)
# IMC links are always <URL> (anonymised), so scams have fewer domains than safe messages. If one label
# showed domains more often, the model could learn "a domain = safe". So among messages with a link,
# scam and safe get the SAME share of real domains (the lower of the two).
df["text"] = df["text"].map(fix_text)
full = [mask_v2(t, True) for t in df["text"]]
has_dom = pd.Series([bool(re.search(r"\b[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}\b", re.sub(r"<[A-Z_]+>", " ", t)))
                     for t in full], index=df.index)
has_bare = pd.Series([("<URL>" in t) for t in full], index=df.index)
dom_share = {}
for label in df["label"].unique():
    m = df["label"] == label
    linked = (has_dom | has_bare)[m].sum()
    dom_share[label] = has_dom[m].sum() / linked if linked else 1.0
target = min(dom_share.get("scam", 1.0), dom_share.get("safe", 1.0), 1 - MIN_BARE_SHARE)   # spam is small: it keeps its own share
keep_dom = pd.Series(True, index=df.index)
for label, share in dom_share.items():
    p_keep = min(1.0, target / share) if share else 1.0
    m = (df["label"] == label) & has_dom
    keep_dom[m] = [random.random() < p_keep for _ in range(m.sum())]
log("3 mask", "domain share among linked messages before: " + ", ".join(f"{k} {v:.0%}" for k, v in dom_share.items())
    + f" -> every label set to {target:.0%}")
df["text"] = [f if k else mask_v2(t, False) for t, f, k in zip(df["text"], full, keep_dom)]
for label in ("safe", "spam", "scam"):
    s = df.loc[df["label"] == label, "text"]
    bare = s.str.contains("<URL>", regex=False).mean()
    dom = s.str.contains(r"\b[a-z0-9-]+\.[a-z]{2,}\b").mean()
    log("3 mask", f"{label:4s}: <URL> in {bare:.0%} | a domain in {dom:.0%}")

# ---------------------------------------------------------------- 4. junk
def real_words(s):
    return len(re.findall(r"[A-Za-z]{2,}", re.sub(r"<[A-Z_]+>", " ", s)))


n = len(df)
df = df[df["text"].map(real_words) >= 3]
log("4 junk", f"removed {n - len(df):,} messages with fewer than 3 real words")

# ---------------------------------------------------------------- 5. known label fixes (same as v1)
fixes = pd.read_csv(RAW / "imc2025/label_fixes.csv", keep_default_na=False)
norm = lambda s: s.str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
fix_keys = set(norm(fixes["text"]))
hand = df["source"].str.startswith("imc") & norm(df["text"]).isin(fix_keys)
low = df["text"].str.lower()
real_otp = (low.str.contains(r"\b(?:otp|code|passcode|pin)\b") & low.str.contains(r"(?:do not|don't|never) share")
            & ~low.str.contains(r"forward|send (?:it|me|us|the)|reply with|share (?:it )?with (?:me|us)|tell me"))
warning = low.str.contains(r"beware of|unsaved number|we will never ask|never ask (?:you )?for")
no_link = ~df["text"].str.contains(r"<URL>|\b[a-z0-9-]+\.[a-z]{2,}\b")
wrong = df["source"].str.startswith("imc") & (df["label"] == "scam") & no_link & (real_otp | warning)
log("5 labels", f"removed {hand.sum():,} hand-reviewed IMC rows + {(wrong & ~hand).sum():,} clearly-real IMC rows")
df = df[~(hand | wrong)]

# ---------------------------------------------------------------- 6. duplicates
df = df.reset_index(drop=True)
df["exact_key"] = norm(df["text"])
df["pattern_key"] = (df["exact_key"].str.replace(r"<[a-z_]+>", " ", regex=True)
                     .str.replace(r"\b[a-z0-9-]+(\.[a-z0-9-]+)+\b", " ", regex=True)        # domains
                     .str.replace(r"\d+", "#", regex=True).str.replace(r"[^a-z#]+", " ", regex=True).str.strip())
conflict = df.groupby("pattern_key")["label"].nunique()
conflict = set(conflict[conflict > 1].index)
n = len(df)
df = df[~df["pattern_key"].isin(conflict)]
log("6 dupes", f"removed {n - len(df):,} rows whose pattern has two labels ({len(conflict):,} patterns)")
n = len(df)
df = df.drop_duplicates("exact_key")
log("6 dupes", f"removed {n - len(df):,} exact copies")
n = len(df)
df = df.drop_duplicates("pattern_key")
log("6 dupes", f"removed {n - len(df):,} same-pattern copies")


def template_key(p):
    """Strip random endings (e.g. '... ~~~ XfvhW') and keep the first 12 words: one key per campaign template."""
    words = [w for w in p.split() if not (len(w) >= 4 and w not in EN_WORDS and not re.search(r"[aeiou]", w[1:]))]
    return " ".join(words[:12])


df["template_key"] = df["pattern_key"].map(template_key)
n = len(df)
df = df.groupby(["template_key", "label"], group_keys=False).head(MAX_PER_TEMPLATE)
log("6 dupes", f"removed {n - len(df):,} extra copies of the same template (max {MAX_PER_TEMPLATE} each)")

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

df = df.reset_index(drop=True)
vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2).fit_transform(df["pattern_key"].str[:800])
dist, idx = NearestNeighbors(n_neighbors=30, metric="cosine", algorithm="brute", n_jobs=-1).fit(vec).kneighbors(vec)
keep = [True] * len(df)
labels = df["label"].tolist()
for i in range(len(df)):
    for d, j in zip(dist[i], idx[i]):
        if j < i and keep[j] and 1 - d >= 0.90 and labels[j] == labels[i]:
            keep[i] = False
            break
n = len(df)
df = df[keep]
log("6 dupes", f"removed {n - len(df):,} near-duplicates (90%+ similar)")

# ---------------------------------------------------------------- 7. families
SCAM_FAMILIES = {
    "bank_account": "banking fake_bank fake_payment_app fake_mobile_money safe_account_scam upi_collect_scam courier_card_scam",
    "login_alert": "credential_phishing fake_account_alert account_takeover fake_social_media hacked_account_promo it_impersonation",
    "otp_theft": "otp_theft pin_theft sim_swap_scam call_forwarding_scam",
    "delivery": "delivery fake_delivery customs_fee_scam",
    "government_tax": "government fake_government fake_tax_refund fake_grant pension_scam jury_duty_scam",
    "police_legal": "fake_police digital_arrest extortion virtual_kidnapping fake_debt_collector",
    "toll_fine": "fake_toll fake_parking",
    "utility_telecom": "telecom fake_telecom fake_utility fake_billing",
    "subscription": "fake_subscription subscription_trap fake_service",
    "prize_lottery": "fake_prize fake_lottery fake_rewards fake_survey fake_promo gambling_scam",
    "job_task": "fake_job task_scam money_mule",
    "investment_crypto": "fake_investment pig_butchering investment_group_scam fake_crypto_exchange crypto_atm_scam "
                         "pyramid_scheme boiler_room timeshare_scam crypto_giveaway seed_phrase_phishing",
    "romance_wrong_number": "romance_scam romance_opener wrong_number wrong_number_opener stranger_opener "
                            "sugar_daddy_scam sextortion",
    "family_impersonation": "family_impersonation hey_mum/dad friend_impersonation family_emergency_scam "
                            "grandparent_scam group_impersonation stranger_money_request",
    "business_email": "ceo_fraud invoice_redirection payroll_diversion purchase_order_fraud",
    "tech_support": "tech_support_scam remote_access_scam callback_scam fake_warranty malware_link malware_apk",
    "marketplace_shopping": "marketplace_scam rental_scam ticket_scam fake_shop fake_booking fake_airline fake_travel "
                            "pet_scam lost_pet_scam lost_item_scam doorstep_scam fake_order_alert qr_code_scam",
    "loan_debt": "fake_loan fake_debt_relief loan_app_extortion fake_loan_forgiveness",
    "charity_health": "fake_charity fake_health fake_pharmacy fake_insurance fake_scholarship fake_school_fee fake_admission",
    "advance_fee_refund": "advance_fee_fraud fake_refund refund_scam overpayment_scam mistaken_payment recovery_scam "
                          "fake_check_scam fake_claim fake_settlement",
}
to_family = {t: f for f, ts in SCAM_FAMILIES.items() for t in ts.split()}
fam = df["family"].str.replace(" ", "_")
scam = df["label"] == "scam"
df.loc[scam, "family"] = fam[scam].map(lambda t: to_family.get(t, "unknown"))
df.loc[df["label"] == "spam", "family"] = "spam"
unmapped = Counter(fam[scam & ~fam.isin(to_family)])
log("7 families", f"scam rows without a family yet (the teacher assigns them in 2c): {sum(unmapped.values()):,} "
                  f"e.g. {dict(unmapped.most_common(5))}")

# ---------------------------------------------------------------- 8. review flags
low = df["text"].str.lower()
promo_words = low.str.contains(r"casino|bonus|free spins|jackpot|\bbet\b|opt ?out|unsubscribe|% off|sale\b")
df["needs_review"] = (
    (df["origin"] != "written") & (
        (df["family"] == "unknown")                                   # no family yet
        | ((df["label"] == "scam") & promo_words)                     # maybe spam, not scam
        | (df["label"] == "spam")                                     # spam vs scam vs safe check
        | (df["origin"] == "translated")))                            # machine translation
log("8 review", f"rows for the AI teacher to re-check: {df['needs_review'].sum():,} of {len(df):,}")

# ---------------------------------------------------------------- 9. report + save
df = df[["text", "label", "family", "channel", "origin", "source", "needs_review"]].reset_index(drop=True)
log("9 counts", "labels: " + ", ".join(f"{k} {v:,}" for k, v in df["label"].value_counts().items()))
log("9 counts", "channels: " + ", ".join(f"{k} {v:,}" for k, v in df["channel"].value_counts().items()))
log("9 counts", "origin: " + ", ".join(f"{k} {v:,}" for k, v in df["origin"].value_counts().items()))
for (src, label), c in df.groupby(["source", "label"]).size().items():
    log("9 counts", f"   {src:20s} {label:4s} {c:6,}")
log("9 counts", "scam families: " + ", ".join(f"{k} {v:,}" for k, v in
                                               df.loc[df["label"] == "scam", "family"].value_counts().items()))
OUT.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUT, index=False)
REPORT.write_text("\n".join(lines) + "\n")
log("9 save", f"{len(df):,} rows -> {OUT} (report: {REPORT})")
