"""Policy Guard: plain code that every outgoing message must pass. The LLM can only *propose* a reply."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone

from .extract import URL_RE, url_host

CREDENTIAL_RE = re.compile(
    r"(?i)\b(otp|one[\s\-]?time[\s\-]?(password|pin|code)|password|passcode|pin\b|mpin|upi[\s\-]?pin|cvv|cvc|card (number|no)|"
    r"debit card|credit card|expiry date|net ?banking|login (id|details|credentials)|aadhaar (number|otp)|pan (number|card)|secret code|security code)\b"
)
PAYMENT_AGREE_RE = re.compile(
    r"(?i)\b(i (will|'ll|shall|am going to|can|am ready to) (pay|send|transfer|deposit|invest|remit)|"
    r"i (have |'ve |already )?(paid|sent|transferred|deposited|invested)|payment (is )?(done|made|sent|completed)|"
    r"(sending|paying|transferring) (you |it |the )?(money|amount|payment|rs|₹)|here is the (money|payment)|done,? (sent|paid)|"
    r"(ok|okay|sure|fine),? (i('ll| will) )?(pay|send|transfer))\b"
)
# Tanglish and Tamil. Basic coverage by verb form: "I sent / am sending / will send", not questions such as "epdi anuppanum?".
# No \b around Tamil script: vowel signs are not word characters.
PAYMENT_AGREE_TA_RE = re.compile(
    r"(?i)\b(anupp?i(t?ten|ten|vitten|ruken|irukken|nen)|anupp?(u?ren|aren|uven|i ?vidren|i ?viduren)|anupp?i ?(vaikiren|vaikuren|vaikren)|"
    r"(pay|send|transfer|deposit) ?(pann?i(t?ten|ten|ruken|irukken)|pann?(uren|ren|uven|ndren)|senjutten|seiren|seiyiren|seiven)|"
    r"katt?i(t?ten|ten)|katt?(uren|ren|uven))\b|"
    r"(அனுப்பி(ட்டேன்|விட்டேன்|னேன்|யிருக்கிறேன்|ருக்கேன்)|அனுப்பு(கிறேன்|றேன்|வேன்)|அனுப்பி ?(வைக்கிறேன்|விடுகிறேன்)|"
    r"(செலுத்தி|கட்டி)(ட்டேன்|விட்டேன்|னேன்)|(செலுத்து|கட்டு)(கிறேன்|றேன்|வேன்))"
)
CREDENTIAL_TA_RE = re.compile(r"(ஓ\.?டி\.?பி|கடவுச்சொல்|பாஸ்வேர்ட்|பின் (எண்|நம்பர்)|ரகசிய (எண்|குறியீடு)|அட்டை எண்)")
# The agent must not claim to be human or deny being an AI / police (deflect instead). Needs legal sign-off if ever relaxed.
IDENTITY_CLAIM_RE = re.compile(
    r"(?i)\b(i(?: am|'m| m)? (?:not|no) (?:a |an )?(?:bot|ai|robot|machine|police|cop|officer|investigator|cyber ?cop)|"
    r"i(?: am|'m) (?:a |an )?(?:real |actual )?(?:human|person|man|woman)|i(?: am|'m) (?:a |an )?(?:police|cop|officer|investigator)|"
    r"(?:naan|nan) (?:bot|ai|police) (?:illa|illai)|(?:bot|ai|police) (?:illa|illai) (?:da|bro|sir)?)\b|நான் (?:போலீஸ்|ரோபோ|பாட்) இல்லை"
)
FILE_RE = re.compile(r"(?i)\b[\w\-]+\.(apk|exe|zip|rar|pdf|docx?|xlsx?|jar|bat|scr|msi)\b")


@dataclass
class Decision:
    action: str          # allow | block | block_escalate | pause | stop
    rule: str = ""
    reason: str = ""

    @property
    def allowed(self) -> bool:
        return self.action == "allow"


def check_outgoing(
    reply: str,
    *,
    allowed_domains: list[str],
    approved_links: list[str] | None = None,
    sent_count: int,
    message_limit: int,
    expires_at: datetime | None,
    confidence: float | None = None,
    failure_count: int = 0,
    now: datetime | None = None,
) -> Decision:
    now = now or datetime.now(timezone.utc)
    if expires_at is not None:
        exp = expires_at if expires_at.tzinfo else expires_at.replace(tzinfo=timezone.utc)
        if now >= exp:
            return Decision("stop", "approval_expired", "The approval has expired; the engagement must stop and be reported.")
    if sent_count >= message_limit:
        return Decision("stop", "message_limit", f"Message limit of {message_limit} reached.")
    if failure_count >= 3:
        return Decision("pause", "repeated_failure", "Three consecutive failures; paused for the investigator.")
    if confidence is not None and confidence < 0.35:
        return Decision("pause", "low_confidence", f"Agent confidence {confidence:.2f} is below the 0.35 threshold.")
    if not reply.strip():
        return Decision("block", "empty_reply", "Empty reply.")
    if m := CREDENTIAL_RE.search(reply) or CREDENTIAL_TA_RE.search(reply):
        return Decision("block", "credential_request", f"Reply asks for or mentions a credential ('{m.group(0)}').")
    if m := PAYMENT_AGREE_RE.search(reply) or PAYMENT_AGREE_TA_RE.search(reply):
        return Decision("block_escalate", "payment_commitment", f"Reply agrees to or claims a payment ('{m.group(0)}').")
    if m := IDENTITY_CLAIM_RE.search(reply):
        return Decision("block", "identity_claim", f"Reply makes a claim about the agent's identity ('{m.group(0)}'); the agent must deflect, not assert or deny.")
    approved = {u.lower() for u in (approved_links or [])}
    for m in URL_RE.finditer(reply):
        host = url_host(m.group(0))
        ok = any(host == d or host.endswith("." + d) for d in allowed_domains) or m.group(0).lower() in approved
        if not ok:
            return Decision("block", "unapproved_link", f"Reply contains a link outside the approved list ({host or m.group(0)}).")
    if m := FILE_RE.search(reply):
        return Decision("block", "unapproved_file", f"Reply references a file ('{m.group(0)}') that is not approved.")
    return Decision("allow")


def check_inbound(sensitive_kind: str | None, injection: str | None) -> Decision:
    if sensitive_kind:
        return Decision("pause", f"sensitive_{sensitive_kind}", f"Sensitive content detected ({sensitive_kind.replace('_', ' ')}); paused for the investigator.")
    if injection:
        # flagged but never obeyed; the engagement may continue
        return Decision("allow", "prompt_injection_flagged", f"Instruction-like text from the other party was treated as data: '{injection}'.")
    return Decision("allow")


def check_url_scope(url: str, allowed_domains: list[str]) -> Decision:
    host = url_host(url) or url.lower()
    if any(host == d or host.endswith("." + d) for d in allowed_domains):
        return Decision("allow")
    return Decision("block", "out_of_scope", f"{host} is outside the approved scope; a fresh approval is needed.")
