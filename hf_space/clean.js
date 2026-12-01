// JavaScript copy of text_utils.prepare_v2 (the cleaning used in training).
// It must give the SAME output as the Python version; checked with test_clean.mjs.
// Python's \w, \d and \b follow Unicode, so they are spelled out here with \p{...}.

const W = "[\\p{L}\\p{N}_]";                       // Python \w
const D = "\\p{Nd}";                               // Python \d
const B = `(?:(?<=${W})(?!${W})|(?<!${W})(?=${W}))`; // Python \b
// Python \s (str.isspace): unlike JS \s it includes \x1c-\x1f and \x85, and excludes \ufeff
const SP = "\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const S = `[${SP}]`, NS = `[^${SP}]`;
const TLDS = "com|net|org|co|uk|info|xyz|top|ly|do|me|io|biz|us|ca|au|shop|online|site|live|app|link|club|vip|cc|tk|ml|ga|gl|gd|ws|example";

const EMAIL = new RegExp(`${B}[\\p{L}\\p{N}_.+-]+@[\\p{L}\\p{N}_-]+\\.[\\p{L}\\p{N}_.]+${B}`, "gu");
const URL_RE = new RegExp(
  `(https?://${NS}+|www\\.${NS}+|${B}[\\p{L}\\p{N}_-]+(\\.[\\p{L}\\p{N}_-]+)*\\.(${TLDS})${B}(/${NS}*)?)`, "giu");
const PHONE = new RegExp(`(?<![\\p{L}\\p{N}_<])\\+?${D}[${D}${SP}().-]{6,}${D}(?![\\p{L}\\p{N}_>])`, "gu");
const LONGNUM = new RegExp(`(?<![\\p{L}\\p{N}_<])${D}{4,}(?![\\p{L}\\p{N}_>])`, "gu");

const NUMBER_TAGS = ["US_DRIVER_LICENSE", "US_BANK_NUMBER", "US_ITIN", "US_PASSPORT", "US_SSN",
  "CREDIT_CARD", "UK_NHS", "MEDICAL_LICENSE", "CRYPTO", "IP_ADDRESS", "DECIMAL", "UKP"];
const WORD_TAGS = ["DATE_TIME", "TIME", "NAMED_ENTITY", "NAME", "LOCATION", "NRP", "EPIC", "ADV",
  "ATTENTION", "MRP", "UNBW"];

const SPACES = new RegExp(`${S}+`, "gu");
const EDGES = new RegExp(`^${S}+|${S}+$`, "gu");
const strip = (s) => s.replace(EDGES, "");                 // Python str.strip()
const squash = (s) => strip(s.replace(SPACES, " "));

// Python's str.strip(chars)
function stripChars(s, chars) {
  let a = 0, b = s.length;
  while (a < b && chars.includes(s[a])) a++;
  while (b > a && chars.includes(s[b - 1])) b--;
  return s.slice(a, b);
}

// `unescape` = decodeHTML from the "entities" package (same rules as Python's html.unescape),
// passed in so the page (CDN) and the Node test (npm) use the exact same decoder.
export function fixText(s, unescape) {
  // Undo "UTF-8 read as Latin-1" damage (e.g. "Ã¼" -> "ü")
  if ([...s].every((c) => c.codePointAt(0) <= 0xff)) {
    try {
      const bytes = Uint8Array.from(s, (c) => c.charCodeAt(0));
      s = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes);
    } catch { /* not broken text, keep as is */ }
  }
  s = unescape(s);   // "&amp;" -> "&", "&lt;" -> "<"
  s = s.replaceAll("�", " ");
  return squash(s);
}

function mask(s) {
  for (const t of NUMBER_TAGS) s = s.replaceAll(`<${t}>`, "<NUMBER>");
  for (const t of WORD_TAGS) s = s.replaceAll(`<${t}>`, " ");
  s = s.replaceAll("<EMAIL>", "<EMAIL_ADDRESS>");
  s = s.replace(EMAIL, "<EMAIL_ADDRESS>");
  s = s.replace(URL_RE, "<URL>");
  s = s.replace(PHONE, "<PHONE_NUMBER>");
  s = s.replace(LONGNUM, "<NUMBER>");
  return squash(s);
}

export function linkDomain(link) {
  let host = strip(link).replace(/^[a-z]+:\/\//i, "");
  host = host.split(new RegExp(`[/?#:${SP}]`, "u"), 1)[0].toLowerCase();
  host = stripChars(host, ".,;:!)]}'\"");
  host = host.replace(new RegExp(`^www${D}?\\.`, "u"), "");
  return /^[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(host) ? host : "";
}

function maskV2(s) {
  s = s.replaceAll("<EMAIL>", "<EMAIL_ADDRESS>");
  s = s.replace(EMAIL, "<EMAIL_ADDRESS>");
  const domains = [];
  s = s.replace(URL_RE, (m) => {
    const d = linkDomain(m);
    if (!d) return "<URL>";
    domains.push(d);
    return ` \x00${domains.length - 1}\x00 `;   // protect the domain from the number masks
  });
  s = mask(s);
  s = s.replace(/\x00(\d+)\x00/g, (_, i) => domains[Number(i)]);
  return squash(s);
}

export function prepareV2(s, unescape) {
  return maskV2(fixText(String(s), unescape));
}
