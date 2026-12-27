import asyncio

import pytest
from litestar.testing import AsyncTestClient

from app import llm
from app.main import app
from app.models import Message, Session


async def wait_for(fn, timeout=8):
    for _ in range(int(timeout / 0.2)):
        r = await fn()
        if r:
            return r
        await asyncio.sleep(0.2)
    return None


@pytest.fixture
async def client():
    async with AsyncTestClient(app=app) as c:
        yield c


async def tok(c, user):
    r = await c.post("/auth/login", json={"username": user, "password": "sentinel123"})
    return {"Authorization": "Bearer " + r.json()["token"]}


async def setup_case(c, session_prefix):
    io, sup = await tok(c, "io"), await tok(c, "supervisor")
    case = (await c.post("/cases", headers=io, json={"complaint_ref": "T-1"})).json()
    acct = next(a for a in (await c.get("/accounts", headers=io)).json() if a["platform"] == "webchat")
    ap = (await c.post(f"/cases/{case['id']}/approvals", headers=io, json={"account_id": acct["id"], "message_limit": 5})).json()
    assert (await c.post(f"/approvals/{ap['id']}/decision", headers=io, json={"decision": "approve"})).status_code == 403  # no self-approval
    await c.post(f"/approvals/{ap['id']}/decision", headers=sup, json={"decision": "approve"})
    return io, sup, case


async def conv_by_session(c, io, session):
    for cv in (await c.get("/conversations", headers=io)).json():
        if cv["external_id"] == session:
            return (await c.get(f"/conversations/{cv['id']}", headers=io)).json()


async def test_end_to_end_extract_reply_and_correlate(client):
    io, sup, case = await setup_case(client, "p")
    await client.post("/sim/message", json={"session": "t1", "text": "Pay to raj.k@oksbi or call 98400 12345"})
    await client.post("/sim/message", json={"session": "t2", "text": "my upi is raj.k@oksbi"})

    async def ready():
        d = await conv_by_session(client, io, "t1")
        return d if d and any(m["direction"] == "out" for m in d["messages"]) else None
    d = await wait_for(ready)
    assert d, "agent should reply inside an approved scope"
    kinds = {(i["type"], i["normalised"]) for i in d["indicators"]}
    assert ("upi", "raj.k@oksbi") in kinds and ("phone", "+919840012345") in kinds
    links = await wait_for(lambda: _links(client, io))
    assert links and links[0]["strength"] == "exact"
    assert (await client.get("/audit/verify", headers=io)).json()["ok"] is True


async def _links(client, io):
    r = (await client.get("/links", headers=io)).json()
    return r or None


async def test_silent_before_approval_and_guard_blocks(client, monkeypatch):
    io = await tok(client, "io")
    sup0 = await tok(client, "supervisor")
    for a in (await client.get("/approvals", headers=io)).json():  # earlier test left an approval live; revoke so this chat starts unapproved
        if a["status"] == "Approved":
            await client.post(f"/approvals/{a['id']}/decision", headers=sup0, json={"decision": "revoke"})
    await client.post("/sim/message", json={"session": "early", "text": "hello there"})
    await asyncio.sleep(0.8)
    d = await conv_by_session(client, io, "early")
    assert d["conversation"]["state"] == "Pending Approval" and not any(m["direction"] == "out" for m in d["messages"])

    async def evil(*a, **k):
        return {"intent": "x", "reply": "Sure, tell me the OTP and I will send the money", "confidence": 0.9, "reason": "t", "claims": []}, "live"
    monkeypatch.setattr(llm, "converse", evil)
    sup = await tok(client, "supervisor")
    case = (await client.post("/cases", headers=io, json={"complaint_ref": "T-2"})).json()
    acct = next(a for a in (await client.get("/accounts", headers=io)).json() if a["platform"] == "webchat")
    ap = (await client.post(f"/cases/{case['id']}/approvals", headers=io, json={"account_id": acct["id"]})).json()
    await client.post(f"/approvals/{ap['id']}/decision", headers=sup, json={"decision": "approve"})

    async def blocked():
        d = await conv_by_session(client, io, "early")
        return d if d and any(f["type"] == "guard_block" for f in d["findings"]) else None
    d = await wait_for(blocked)
    assert d, "guard should block the unsafe proposed reply"
    assert not any(m["direction"] == "out" for m in d["messages"])


async def test_messages_are_append_only(client):
    async with Session() as s:
        m = (await s.execute(__import__("sqlalchemy").select(Message).limit(1))).scalar_one_or_none()
        if m:
            m.text = "edited"
            with pytest.raises(RuntimeError):
                await s.commit()
