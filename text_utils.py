"""
Shared text cleaning used by BOTH training data (clean_data.py) and live checks (predict.py),
so the model always sees messages in the same format.
"""

import html
import re

def fix_text(s):
    # Undo "UTF-8 read as Latin-1" damage (e.g. "Ã¼" -> "ü")
    try:
        s = s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    s = html.unescape(s)                       # "&amp;" -> "&", "&lt;" -> "<"
    s = s.replace("\ufffd", " ")               # unreadable symbol
    s = re.sub(r"\s+", " ", s).strip()         # tidy spaces / line breaks
    return s



# IMC number-like tags the masking tool used (often wrongly) -> one <NUMBER> tag
NUMBER_TAGS = ["US_DRIVER_LICENSE", "US_BANK_NUMBER", "US_ITIN", "US_PASSPORT", "US_SSN",
               "CREDIT_CARD", "UK_NHS", "MEDICAL_LICENSE", "CRYPTO", "IP_ADDRESS", "DECIMAL", "UKP"]
# IMC word tags we can't reproduce in the safe data -> removed
WORD_TAGS = ["DATE_TIME", "TIME", "NAMED_ENTITY", "NAME", "LOCATION", "NRP", "EPIC", "ADV",
             "ATTENTION", "MRP", "UNBW"]
KEEP_TAGS = ["URL", "PHONE_NUMBER", "EMAIL_ADDRESS", "NUMBER"]

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")
URL = re.compile(r"(https?://\S+|www\.\S+|\b[\w-]+(\.[\w-]+)*\.(com|net|org|co|uk|info|xyz|top|ly|do|me|io|"
                 r"biz|us|ca|au|shop|online|site|live|app|link|club|vip|cc|tk|ml|ga|gl|gd|ws|example)\b(/\S*)?)", re.I)
PHONE = re.compile(r"(?<![\w<])\+?\d[\d\s().-]{6,}\d(?![\w>])")
LONGNUM = re.compile(r"(?<![\w<])\d{4,}(?![\w>])")


def mask(s):
    for t in NUMBER_TAGS:
        s = s.replace(f"<{t}>", "<NUMBER>")
    for t in WORD_TAGS:
        s = s.replace(f"<{t}>", " ")
    s = s.replace("<EMAIL>", "<EMAIL_ADDRESS>")
    s = EMAIL.sub("<EMAIL_ADDRESS>", s)
    s = URL.sub("<URL>", s)
    s = PHONE.sub("<PHONE_NUMBER>", s)
    s = LONGNUM.sub("<NUMBER>", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def prepare(s):
    """Fix broken text, then mask links/phones/emails/long numbers."""
    return mask(fix_text(str(s)))


# ---------------------------------------------------------------- v2: keep link domains
# v1 hid every link as <URL>. v2 keeps the link's domain (e.g. "usps-redeliver.top"), because a
# look-alike domain is often the only clue. Paths, query strings and tracking codes are dropped.

def link_domain(link):
    """'https://www.usps-redeliver.top/track?id=1' -> 'usps-redeliver.top'"""
    host = re.sub(r"^[a-z]+://", "", link.strip(), flags=re.I)
    host = re.split(r"[/?#:\s]", host, maxsplit=1)[0].lower().strip(".,;:!)]}'\"")
    host = re.sub(r"^www\d?\.", "", host)
    return host if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", host) else ""


def mask_v2(s, keep_domains=True):
    """Like mask(), but links become their domain (or <URL> when keep_domains is False or unknown)."""
    s = s.replace("<EMAIL>", "<EMAIL_ADDRESS>")
    s = EMAIL.sub("<EMAIL_ADDRESS>", s)
    domains = []

    def keep(m):
        d = link_domain(m.group(0)) if keep_domains else ""
        if not d:
            return "<URL>"
        domains.append(d)
        return f" \x00{len(domains) - 1}\x00 "            # protect the domain from the number masks

    s = URL.sub(keep, s)
    s = mask(s)                                            # phones, long numbers, IMC tags
    s = re.sub(r"\x00(\d+)\x00", lambda m: domains[int(m.group(1))], s)
    return re.sub(r"\s+", " ", s).strip()


def prepare_v2(s, keep_domains=True):
    """v2: fix broken text, then mask phones/emails/long numbers and keep link domains."""
    return mask_v2(fix_text(str(s)), keep_domains)
