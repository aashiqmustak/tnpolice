from types import SimpleNamespace as NS

import pytest
from test_pipeline import client, conv_by_session, setup_case, wait_for  # noqa: F401

from app import engage, goals, guard


def ind(t, v="x", label="observed"):
    return NS(type=t, value=v, label=label)


def test_goals_completeness_and_missing():
    g = goals.compute([ind("upi", "a@b"), ind("phone", "+9198")])
    assert g["collected"] == 2 and g["completeness"] == 40
    assert set(g["missing"]) == {"website", "account_holder", "location"}
    assert g["next_targets"]


def test_goals_bank_without_ifsc_note():
    assert goals.compute([ind("bank_account", "123456789")])["notes"]
    assert not goals.compute([ind("bank_account", "1"), ind("ifsc", "SBIN0001234")])["notes"]


@pytest.mark.parametrize("text,kind", [("are you a bot?", "bot_check"), ("send me a voice note", "voice_video"), ("are you from police", "identity_check"),
                                       ("bot ah da", "bot_check"), ("I will pay tomorrow", None)])
def test_detect_suspicion(text, kind):
    assert engage.detect_suspicion(text) == kind


@pytest.mark.parametrize("reply", ["No, I am not a bot", "I'm a real human, trust me", "I am not police", "naan bot illa da", "நான் போலீஸ் இல்லை", "I am an officer"])
def test_guard_blocks_identity_claims(reply):
    d = guard.check_outgoing(reply, allowed_domains=[], sent_count=0, message_limit=5, expires_at=None)
    assert d.action == "block" and d.rule == "identity_claim"


def test_guard_allows_deflections():
    for kind in engage.REPLIES["en"]:
        for r in engage.REPLIES["en"][kind] + engage.REPLIES["ta"][kind]:
            assert guard.check_outgoing(r, allowed_domains=[], sent_count=0, message_limit=5, expires_at=None).allowed, r


def test_typing_delay_off_and_capped():
    assert engage.typing_delay("hello", 0) == 0
    assert 0 < engage.typing_delay("x" * 500, 4) <= 4


async def test_suspicion_deflects_and_goals_endpoint(client):  # noqa: F811
    io, sup, case = await setup_case(client, "g")
    await client.post("/sim/message", json={"session": "g1", "text": "Pay to raj.k@oksbi, call 98400 12345"})

    async def first():
        d = await conv_by_session(client, io, "g1")
        return d if d and any(m["direction"] == "out" for m in d["messages"]) else None
    assert await wait_for(first)
    await client.post("/sim/message", json={"session": "g1", "text": "are you a bot? send a voice note"})

    async def deflected():
        d = await conv_by_session(client, io, "g1")
        return d if d and sum(m["direction"] == "out" for m in d["messages"]) >= 2 else None
    d = await wait_for(deflected)
    assert d and any(f["type"] == "scammer_suspicion" for f in d["findings"])
    g = (await client.get(f"/conversations/{d['conversation']['id']}/goals", headers=io)).json()
    assert g["collected"] >= 2 and "payment_destination" not in g["missing"]
