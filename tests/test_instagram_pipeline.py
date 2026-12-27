import json
from unittest.mock import AsyncMock

import httpx
import pytest

from app.config import settings
from app.main import CONNECTORS
from test_pipeline import client, tok, wait_for
from test_whatsapp import sign


@pytest.fixture
def ig(monkeypatch):
    for key in ("meta_page_token", "meta_verify_token", "meta_app_secret"):
        monkeypatch.setattr(settings, key, "local-test")
    monkeypatch.setattr(settings, "instagram_account_id", "987")
    return CONNECTORS["instagram"]


def event():
    return {"object": "instagram", "entry": [{"id": "987", "messaging": [
        {"sender": {"id": "123"}, "recipient": {"id": "987"},
         "message": {"mid": "ig-test", "text": "Test received?"}}]}]}


def test_isolation(ig, monkeypatch):
    p = event()
    assert len(ig.receive(p)) == 1
    assert not ig.receive(dict(p, object="page"))
    for flag in ("is_echo", "is_deleted"):
        packet = event()
        packet["entry"][0]["messaging"][0]["message"][flag] = True
        assert not ig.receive(packet)
    monkeypatch.setattr(settings, "instagram_account_id", "888")
    assert not ig.receive(p)
    monkeypatch.setattr(settings, "instagram_account_id", "")
    assert not ig.receive(p)


async def test_delivery(ig, monkeypatch):
    post = AsyncMock(side_effect=[httpx.Response(200, request=httpx.Request("POST", "https://example.com"), json={}), httpx.Response(200, request=httpx.Request("POST", "https://example.com"), json={"message_id": "ok"})])
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    assert not (await ig.send("123", "test")).ok
    assert (await ig.send("123", "test")).ok
    assert post.call_args.kwargs["json"]["recipient"]["id"] == "123"


@pytest.fixture
async def restore_account(client):
    from app.models import Session, PlatformAccount
    from sqlalchemy import select
    async with Session() as db:
        row = await db.scalar(select(PlatformAccount).where(PlatformAccount.platform == "instagram"))
        keys = ("status", "status_note", "verified_inbound", "verified_outbound")
        saved = {key: getattr(row, key) for key in keys}
        account_id = row.id
    yield
    async with Session() as db:
        row = await db.get(PlatformAccount, account_id)
        for key, value in saved.items():
            setattr(row, key, value)
        await db.commit()


async def test_signed_dm(client, ig, monkeypatch, restore_account):
    from app.connectors.base import DeliveryResult
    send = AsyncMock(return_value=DeliveryResult(True, "ig-reply"))
    monkeypatch.setattr(ig, "send", send)
    io, sup = await tok(client, "io"), await tok(client, "supervisor")

    async def account():
        rows = (await client.get("/accounts", headers=io)).json()
        return next(row for row in rows if row["platform"] == "instagram")

    raw = json.dumps(event()).encode()
    assert (await client.post("/webhooks/meta", content=raw, headers=sign(raw))).status_code == 200

    async def inbound():
        return (await account())["verified_inbound"]

    assert await wait_for(inbound)
    send.assert_not_called()
    case = (await client.post("/cases", headers=io, json={"complaint_ref": "TEST-IG"})).json()
    approval = (await client.post(f"/cases/{case['id']}/approvals", headers=io,
                json={"account_id": (await account())["id"], "message_limit": 1})).json()
    assert (await client.post(f"/approvals/{approval['id']}/decision", headers=sup,
            json={"decision": "approve"})).is_success

    async def connected():
        return (await account())["status"] == "Connected"

    assert await wait_for(connected)
    send.assert_awaited_once()
    await client.post(f"/approvals/{approval['id']}/decision", headers=sup, json={"decision": "revoke"})


async def test_scoped_delivery_test(client, ig, monkeypatch, restore_account):
    from app.connectors.base import DeliveryResult
    from app.models import Session, Message, Conversation
    from sqlalchemy import select

    send = AsyncMock(return_value=DeliveryResult(True, "out-" + "y" * 200))
    monkeypatch.setattr(ig, "send", send)
    io, sup = await tok(client, "io"), await tok(client, "supervisor")
    packet = event()
    dm = packet["entry"][0]["messaging"][0]
    dm["sender"]["id"] = "5678"
    dm["message"] = {"mid": "x" * 250, "text": "SIDAZ delivery test ABCD1234"}
    raw = json.dumps(packet).encode()
    for _ in range(2):
        assert (await client.post("/webhooks/meta", content=raw, headers=sign(raw))).status_code == 200
    async with Session() as db:
        msg = (await db.execute(select(Message).where(Message.external_msg_id == "x" * 250))).scalar_one()
        conv = await db.get(Conversation, msg.conversation_id)
        assert conv.state == "Pending Approval"
    case = (await client.post("/cases", headers=io, json={"complaint_ref":"IG-DELIVERY"})).json()
    req = await client.post(f"/cases/{case['id']}/approvals", headers=io,
                            json={"account_id":conv.platform_account_id, "test_message_id":msg.id})
    approval = req.json()
    assert approval["message_limit"] == 1
    view = (await client.get(f"/conversations/{conv.id}", headers=io)).json()
    assert view["conversation"]["delivery_test"]
    duplicate = await client.post(f"/cases/{case['id']}/approvals", headers=io,
                                  json={"account_id":conv.platform_account_id, "test_message_id":msg.id})
    assert duplicate.status_code == 400
    send.assert_not_called()
    assert (await client.post(f"/approvals/{approval['id']}/decision", headers=sup,
                              json={"decision":"approve"})).is_success

    async def finished():
        async with Session() as db:
            return (await db.get(Conversation, conv.id)).state == "Completed"
    assert await wait_for(finished)
    send.assert_awaited_once_with("5678", "SIDAZ received your delivery test. This is an automated reply.")
    assert (await client.post(f"/conversations/{conv.id}/send", headers=io, json={"text":"again"})).status_code == 400
    assert (await client.post(f"/approvals/{approval['id']}/decision", headers=sup,
                              json={"decision":"approve"})).status_code == 400
    assert send.await_count == 1


async def test_workshop_isolated_two_turns(client, ig, monkeypatch, restore_account):
    from app import llm
    from app.models import Session, Message, Conversation
    from app.connectors.base import DeliveryResult
    from sqlalchemy import select

    send = AsyncMock(return_value=DeliveryResult(True, "workshop-out"))
    model = AsyncMock(side_effect=[{"reply": "What time is pottery?", "confidence": .95},
                                  {"reply": "Are materials included at noon?", "confidence": .91}])
    monkeypatch.setattr(ig, "send", send)
    monkeypatch.setattr(llm, "_gemini", model)
    monkeypatch.setattr(llm, "live_enabled", lambda: True)
    io, sup = await tok(client, "io"), await tok(client, "supervisor")

    async def inbound(mid, text, sender="6677"):
        packet = event()
        dm = packet["entry"][0]["messaging"][0]
        dm["sender"]["id"] = sender
        dm["message"] = {"mid": mid, "text": "SIDAZ AI test R54B887Z: " + text}
        raw = json.dumps(packet).encode()
        assert (await client.post("/webhooks/meta", content=raw, headers=sign(raw))).is_success

    await inbound("ai-one", "Weekend pottery workshop")
    async with Session() as db:
        msg = await db.scalar(select(Message).where(Message.external_msg_id == "ai-one"))
        conv = await db.get(Conversation, msg.conversation_id)
        assert conv.delivery_test and conv.state == "Pending Approval"
    case = (await client.post("/cases", headers=io, json={"complaint_ref": "IG-AI"})).json()
    approval = (await client.post(f"/cases/{case['id']}/approvals", headers=io,
                 json={"account_id": conv.platform_account_id, "test_message_id": msg.id})).json()
    assert approval["message_limit"] == 2
    model.assert_not_called()
    assert (await client.post(f"/approvals/{approval['id']}/decision", headers=sup,
                              json={"decision":"approve"})).is_success

    async def replied():
        return send.await_count == 1
    assert await wait_for(replied)
    await inbound("ai-other", "Different sender", "8877")
    await inbound("ai-two", "At noon")
    await inbound("ai-two", "At noon")

    async def finished():
        async with Session() as db:
            return (await db.get(Conversation,conv.id)).state == "Completed"
    assert await wait_for(finished)
    await inbound("ai-three", "Extra")
    assert [call.args for call in send.await_args_list] == [
        ("6677", "What time is pottery?"), ("6677", "Are materials included at noon?")]
    assert model.await_count == 2
    assert [m["text"] for m in json.loads(model.await_args.args[0])["conversation"]] == [
        "Weekend pottery workshop", "What time is pottery?", "At noon"]
    view = (await client.get(f"/conversations/{conv.id}", headers=io)).json()
    assert view["approval"]["status"] == "Revoked"
    assert [n["llm_mode"] for n in view["notes"]] == ["live","live"]


async def test_workshop_never_uses_mock(monkeypatch):
    from app import llm
    monkeypatch.setattr(llm, "live_enabled", lambda: False)
    with pytest.raises(RuntimeError):
        await llm.workshop_reply([])
    monkeypatch.setattr(llm, "live_enabled", lambda: True)
    monkeypatch.setattr(llm, "_gemini", AsyncMock(return_value={"reply":"", "confidence":1}))
    with pytest.raises(ValueError):
        await llm.workshop_reply([])
