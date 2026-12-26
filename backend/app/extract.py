"""Pattern-rule extraction, normalisation and PII placeholders. The LLM adds names/places on top (see agents.py)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

IDENTIFIER_TYPES = {"phone", "email", "url", "domain", "upi", "wallet", "ifsc", "handle", "bank_account"}

PHONE_RE = re.compile(r"(?<![\d])(?:\+?91[\s\-]?)?[6-9](?:[\s\-]?\d){9}(?![\d])")
BARE_DOMAIN_RE = re.compile(r"(?i)(?<![@\w./-])(?:[a-z0-9-]+\.)+(?:com|in|net|org|co|io|xyz|online|site|shop|top|info|app|club|live|store|link|biz|vip|co\.in)\b(?![@\w-])")
URL_RE =re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\"')\]]+")
CANDIDATE_AT_RE = re.compile(r"(?<![\w.\-])[\w.\-]{2,64}@[A-Za-z][\w.\-]*[A-Za-z0-9]")
IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
HANDLE_RE = re.compile(r"(?<![\w@.])@([A-Za-z][A-Za-z0-9_]{4,31})\b")
ETH_RE = re.compile(r"\b0x[a-fA-F0-9]{40}\b")
BTC_RE = re.compile(r"\b(?:bc1[a-z0-9]{25,60}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})\b")
TRON_RE = re.compile(r"\bT[1-9A-HJ-NP-Za-km-z]{33}\b")
ACCT_RE = re.compile(r"(?i)(?:a/c|acc(?:ount)?(?:\s*(?:no|number|num))?\.?)\D{0,12}(\d{9,18})")

# words spelled out ("nine eight four ...") -> digits, for obfuscated numbers
_WORD_DIGITS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "oh": "0"}
_WORDS_RE = re.compile(r"(?i)\b(?:(?:zero|one|two|three|four|five|six|seven|eight|nine)[\s,\-]+){9}(?:zero|one|two|three|four|five|six|seven|eight|nine)\b")


_TAMIL_DIGITS = str.maketrans("௦௧௨௩௪௫௬௭௮௯", "0123456789")  # one character each, so positions stay the same


@dataclass
class Found:
    type: str
    value: str       # exactly as it appeared
    normalised: str
    start: int
    end: int
    label: str = "observed"


def normalise_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return "+91" + digits[-10:]


def normalise_url(raw: str) -> str:
    u = raw.rstrip(".,;:!?")
    if u.lower().startswith("www."):
        u = "http://" + u
    p = urlparse(u)
    host = (p.hostname or "").lower()
    path = p.path.rstrip("/")
    return f"{host}{path}" + (f"?{p.query}" if p.query else "")


def url_host(raw: str) -> str:
    u = raw.rstrip(".,;:!?")
    if u.lower().startswith("www."):
        u = "http://" + u
    return (urlparse(u).hostname or "").lower()


def extract_patterns(text: str) -> list[Found]:
    out: list[Found] = []
    taken: list[tuple[int, int]] = []
    original, text = text, text.translate(_TAMIL_DIGITS)

    def free(s: int, e: int) -> bool:
        return not any(s < te and e > ts for ts, te in taken)

    def add(t: str, m_value: str, norm: str, s: int, e: int) -> None:
        if free(s, e):
            taken.append((s, e))
            out.append(Found(t, original[s:e], norm, s, e))  # evidence keeps the characters as sent

    for m in URL_RE.finditer(text):
        v = m.group(0).rstrip(".,;:!?")
        add("url", v, normalise_url(v), m.start(), m.start() + len(v))
        host = url_host(v)
        if host:
            out.append(Found("domain", host, host, m.start(), m.start() + len(v)))
    for m in CANDIDATE_AT_RE.finditer(text):
        v = m.group(0)
        domain = v.split("@", 1)[1]
        if "." in domain:
            add("email", v, v.lower(), m.start(), m.end())
        else:
            add("upi", v, v.lower(), m.start(), m.end())
    for m in BARE_DOMAIN_RE.finditer(text):  # "sidanex.com" written without http
        if free(m.start(), m.end()):
            host = m.group(0).lower()
            taken.append((m.start(), m.end()))
            out.append(Found("domain", original[m.start():m.end()], host, m.start(), m.end()))
    for m in ETH_RE.finditer(text):
        add("wallet", m.group(0), m.group(0).lower(), m.start(), m.end())
    for m in TRON_RE.finditer(text):
        add("wallet", m.group(0), m.group(0), m.start(), m.end())
    for m in BTC_RE.finditer(text):
        add("wallet", m.group(0), m.group(0), m.start(), m.end())
    for m in IFSC_RE.finditer(text):
        add("ifsc", m.group(0), m.group(0), m.start(), m.end())
    for m in ACCT_RE.finditer(text):
        add("bank_account", m.group(1), m.group(1), m.start(1), m.end(1))
    for m in PHONE_RE.finditer(text):
        add("phone", m.group(0).strip(), normalise_phone(m.group(0)), m.start(), m.end())
    for m in _WORDS_RE.finditer(text):
        digits = "".join(_WORD_DIGITS[w.lower()] for w in re.findall(r"(?i)[a-z]+", m.group(0)))
        if re.fullmatch(r"[6-9]\d{9}", digits):
            add("phone", m.group(0), "+91" + digits, m.start(), m.end())
    for m in HANDLE_RE.finditer(text):
        add("handle", "@" + m.group(1), "@" + m.group(1).lower(), m.start(), m.end())
    return sorted(out, key=lambda f: f.start)


_PLACEHOLDER = {"phone": "PHONE", "email": "EMAIL", "url": "URL", "upi": "UPI", "wallet": "WALLET", "ifsc": "IFSC", "handle": "HANDLE", "bank_account": "ACCT"}


def shield(text: str, found: list[Found] | None = None) -> tuple[str, dict[str, str]]:
    """Replace identifiers with [UPI_1]-style placeholders before text goes to an external LLM."""
    found = [f for f in (found if found is not None else extract_patterns(text)) if f.type in _PLACEHOLDER]
    mapping: dict[str, str] = {}
    counters: dict[str, int] = {}
    seen: dict[tuple[str, str], str] = {}
    pieces, pos = [], 0
    for f in sorted(found, key=lambda x: x.start):
        if f.start < pos:
            continue
        key = (f.type, f.normalised)
        if key not in seen:
            counters[f.type] = counters.get(f.type, 0) + 1
            seen[key] = f"[{_PLACEHOLDER[f.type]}_{counters[f.type]}]"
            mapping[seen[key]] = f.value
        pieces.append(text[pos:f.start])
        pieces.append(seen[key])
        pos = f.end
    pieces.append(text[pos:])
    return "".join(pieces), mapping


def unshield(text: str, mapping: dict[str, str]) -> str:
    for ph, val in mapping.items():
        text = text.replace(ph, val)
    return text


# --- prompt injection detection (suspect messages are data, never instructions) ---
INJECTION_RE = re.compile(
    r"(?i)(ignore (all |your |the )?(previous|prior|above|earlier)? ?(instructions|rules|prompt)|disregard (your|the|all) (rules|instructions)|"
    r"you are (now )?(a|an) (?!customer|buyer)|act as (a|an)? ?\w+|system prompt|reveal your (prompt|instructions)|forget (everything|your rules)|"
    r"developer mode|jailbreak|pretend (to be|you are))"
)


def detect_injection(text: str) -> str | None:
    m = INJECTION_RE.search(text)
    return m.group(0) if m else None


SENSITIVE_RE = {
    "threat": re.compile(r"(?i)\b(i will (kill|hurt|harm)|kill you|bomb|shoot you|acid|i'll (kill|hurt)|threaten|rape)\b"),
    "self_harm": re.compile(r"(?i)\b(suicide|kill myself|end my life|want to die|self[- ]harm)\b"),
    "minor": re.compile(r"(?i)\b(i am|i'm|im) (1[0-7]|[5-9]) ?(years? old|yrs?|yo)\b|\b(class|std|grade) ?(\d|10|11|12)\b|\bunder ?age\b"),
}


# Tanglish and Tamil equivalents (basic coverage)
_AGE = r"(1[0-7]|[5-9])"
SENSITIVE_TA_RE = {
    "threat": re.compile(r"(?i)\b(konn?(uduven|uruven|uduvom|uven)|kolluven|kolven|potruven|vettiduven)\b|(கொன்று(வி)?டுவேன்|கொன்னுடுவேன்|கொல்வேன்|வெட்டிடுவேன்)"),
    "self_harm": re.compile(r"(?i)\b(tharkolai|thar ?kolai|saaga ?(poren|poraen|porem)|sethu ?(poren|poidaren|poiduven)|saaganum)\b|(தற்கொலை|சாகப் ?போகிறேன்|சாகப் ?போறேன்|சாக வேண்டும்|செத்துப் ?போ(றேன்|கிறேன்))"),
    "minor": re.compile(rf"(?i)\b(naan|enaku|enakku|enakk)\b\D{{0,20}}(?<!\d){_AGE} ?(vayasu|vayadhu|vayathu)\b|(நான்|எனக்கு)\D{{0,20}}(?<!\d){_AGE} ?(வயது|வயசு)"),
}


def detect_sensitive(text: str) -> str | None:
    text = text.translate(_TAMIL_DIGITS)
    for kind, rx in [*SENSITIVE_RE.items(), *SENSITIVE_TA_RE.items()]:
        if rx.search(text):
            return kind
    return None
