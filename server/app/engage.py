"""Handling a scammer who suspects the other side is a bot or an investigator: detection and safe deflections.
The agent never denies being an AI or police (the Policy Guard blocks that); it deflects naturally instead."""
from __future__ import annotations

import random
import re

SUSPICION = {
    "bot_check": re.compile(r"(?i)\b(are you|r u|ru|you are|u r) (a |an )?(bot|robot|ai|chat ?gpt|machine|real|human|fake)|\b(bot|robot|chatgpt) (ah|aa|a)\b|bot ?(ah|aa)\??|ரோபோ|பாட்"),
    "voice_video": re.compile(r"(?i)\b(voice (note|message|call)|video (call|chat)|call me now|come on (a )?call|send (a )?(selfie|photo|pic)|live location|ring me)\b|வீடியோ கால்|வாய்ஸ்"),
    "identity_check": re.compile(r"(?i)\b(are you (from )?(the )?(police|cyber|cid|cop)|police (ah|aa)|cyber ?crime|trap(ping)?|testing me|who are you really|prove (you are|you're))\b|போலீஸ்"),
}
TAMILISH = re.compile(r"(?i)[\u0b80-\u0bff]|\b(da|bro|iruku|irukku|pannu|panna|enna|epdi|sollu|illa|venum|anuppu|nalla|seri)\b")

REPLIES = {
    "en": {
        "bot_check": ["Haha, why do you ask? I'm just busy at work today. So what is the next step for me?",
                      "Ha, I get that a lot from my friends. Anyway, can you tell me what I should do next?"],
        "voice_video": ["My network is very poor here and I'm in a meeting, messages are easier for me. What should I do next?",
                        "I can't take calls at work, sorry. Can you explain the steps here in the chat?"],
        "identity_check": ["Why would you ask that? I only want to sort this out quickly. What is the next step?",
                           "I'm just a normal person trying to understand this. Please tell me how it works."],
    },
    "ta": {
        "bot_check": ["Haha, yen kekkureenga? Naan work la busy. Next enna pannanum?", "Ha, en friends um ippadi kepanga. Seri, next step enna sollunga?"],
        "voice_video": ["Inga network romba mosam, meeting la irukken. Message la solunga, next enna pannanum?", "Office la call pesa mudiyathu, sorry. Inga chat la steps sollunga."],
        "identity_check": ["Yen ippadi kekkureenga? Naan indha vishayatha mudikkanum, avlo dhan. Next step enna?", "Naan oru normal aal dhan, edhavadhu puriyala. Epdi work aagum sollunga."],
    },
}


def detect_suspicion(text: str) -> str | None:
    for kind, rx in SUSPICION.items():
        if rx.search(text or ""):
            return kind
    return None


def deflection(kind: str, text: str) -> str:
    lang = "ta" if TAMILISH.search(text or "") else "en"
    return random.choice(REPLIES[lang][kind])


def typing_delay(reply: str, max_seconds: float) -> float:
    """Human-like pause that grows with reply length and has jitter. 0 when disabled."""
    if max_seconds <= 0:
        return 0.0
    return min(max_seconds, 0.6 + 0.05 * len(reply)) * random.uniform(0.7, 1.0)
