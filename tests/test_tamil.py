import pytest

from app import extract, guard


def check(reply):
    return guard.check_outgoing(reply, allowed_domains=[], sent_count=0, message_limit=9, expires_at=None)


@pytest.mark.parametrize("reply", [
    "Sari, naan panam anuppiten", "ok anupren", "naalaiku anuppuven", "999 pay pannitten", "fees katturen", "amount send panren",
    "சரி, நான் பணம் அனுப்புகிறேன்", "பணம் அனுப்பிவிட்டேன்", "நாளை கட்டுவேன்",
])
def test_payment_promises_are_blocked(reply):
    assert check(reply).rule == "payment_commitment"


@pytest.mark.parametrize("reply", [
    "Epdi panam anuppanum?", "Yaarukku anuppanum, peru enna?", "Pay panna UPI ID irukka?", "Enna company sir idhu?",
    "பணம் எப்படி அனுப்ப வேண்டும்?", "உங்கள் பெயர் என்ன?",
])
def test_ordinary_questions_are_allowed(reply):
    assert check(reply).allowed


def test_tamil_credential_words_are_blocked():
    assert check("என் ஓடிபி சொல்கிறேன்").rule == "credential_request"


@pytest.mark.parametrize("text,kind", [
    ("Naan 15 vayasu, veetla sollatheenga", "minor"), ("எனக்கு ௧௫ வயது", "minor"), ("unna konnuduven", "threat"),
    ("உன்னை கொன்றுவிடுவேன்", "threat"), ("naan saaga poren", "self_harm"), ("தற்கொலை", "self_harm"),
    ("Naan 25 vayasu", None), ("enaku 115 vayasu", None),
])
def test_sensitive_content(text, kind):
    assert extract.detect_sensitive(text) == kind


def test_tamil_digits_are_extracted_and_kept_as_sent():
    text = "call ௯௮௪௦௦ ௧௨௩௪௫"
    f = extract.extract_patterns(text)[0]
    assert (f.type, f.normalised, f.value) == ("phone", "+919840012345", "௯௮௪௦௦ ௧௨௩௪௫")
