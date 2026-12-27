import asyncio
import json
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select

from app import observe, orchestration, service
from app.config import settings
from app.models import Approval, Conversation, Session
from test_pipeline import client, conv_by_session, setup_case, tok, wait_for  # noqa: F401  (client is a fixture)


def _cfg(monkeypatch, host="http://langfuse.internal:3000", pk="pk-test", sk="sk-test", cloud=False):
    monkeypatch.setattr(settings, "langfuse_host", host)
    monkeypatch.setattr(settings, "langfuse_public_key", pk)
    monkeypatch.setattr(settings, "langfuse_secret_key", sk)
    monkeypatch.setattr(settings, "langfuse_allow_cloud", cloud)


KW = dict(conversation_id=7, case_ref="CASE/2026/000007", model="gemini-test", mode="live", input_text="OTHER: pay to [UPI_1]", output_text="Account name ennathu?",
          started=datetime.now(timezone.utc), ended=datetime.now(timezone.utc), guard_action="allow", guard_rule="", confidence=0.9, intent="gather_payment_details")


# ---------------- Langfuse ----------------
def test_langfuse_off_by_default(monkeypatch):
    _cfg(monkeypatch, host="", pk="", sk="")
    assert observe.status()["enabled"] is False


def test_langfuse_cloud_is_refused_unless_explicitly_allowed(monkeypatch):
    _cfg(monkeypatch, host="https://cloud.langfuse.com")
    st = observe.status()
    assert st["enabled"] is False and "refused" in st["reason"]
    _cfg(monkeypatch, host="https://cloud.langfuse.com", cloud=True)
    assert observe.status()["enabled"] is True


def test_batch_has_generation_and_guard_scores_and_never_a_raw_identifier():
    kw = dict(KW, input_text="OTHER: pay to raj.k@oksbi call 98400 12345", output_text="ok send to raj.k@oksbi")
    batch = observe.build_batch(**kw)
    types = [e["type"] for e in batch]
    assert types == ["trace-create", "generation-create", "score-create", "score-create"]
    blob = json.dumps(batch)
    assert "raj.k@oksbi" not in blob and "98400 12345" not in blob and "[UPI_1]" in blob
    gen = next(e for e in batch if e["type"] == "generation-create")["body"]
    assert gen["model"] == "gemini-test" and gen["traceId"] == batch[0]["body"]["id"]
    assert batch[0]["body"]["sessionId"] == "conversation-7"
    assert next(e for e in batch if e["body"].get("name") == "policy_guard_allowed")["body"]["value"] == 1


def test_blocked_reply_scores_zero_with_rule():
    batch = observe.build_batch(**dict(KW, guard_action="block", guard_rule="credential_request"))
    sc = next(e for e in batch if e["body"].get("name") == "policy_guard_allowed")["body"]
    assert sc["value"] == 0 and "credential_request" in sc["comment"]


async def test_batch_is_posted_with_basic_auth_to_the_configured_host(monkeypatch):
    _cfg(monkeypatch)
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["auth"], seen["body"] = str(req.url), req.headers.get("authorization"), json.loads(req.content)
        return httpx.Response(207, json={"successes": [], "errors": []})
    monkeypatch.setattr(observe, "_client_factory", lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    observe.record_reply(**KW)
    await observe.flush()
    assert seen["url"] == "http://langfuse.internal:3000/api/public/ingestion" and seen["auth"].startswith("Basic ")
    assert len(seen["body"]["batch"]) == 4


async def test_mock_mode_is_not_traced_and_outage_is_harmless(monkeypatch):
    _cfg(monkeypatch)
    calls = []
    monkeypatch.setattr(observe, "_client_factory", lambda: httpx.AsyncClient(transport=httpx.MockTransport(lambda r: calls.append(1) or httpx.Response(200))))
    observe.record_reply(**dict(KW, mode="mock"))
    await observe.flush()
    assert calls == []

    def boom(req):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(observe, "_client_factory", lambda: httpx.AsyncClient(transport=httpx.MockTransport(boom)))
    observe.record_reply(**KW)
    await observe.flush()  # must not raise


# ---------------- Temporal / orchestration ----------------
async def test_unreachable_temporal_falls_back_to_inline(monkeypatch):
    monkeypatch.setattr(settings, "orchestrator", "temporal")
    monkeypatch.setattr(settings, "temporal_address", "127.0.0.1:1")
    monkeypatch.setattr(orchestration, "_client", None)
    ran = []

    async def fake_now(cid):
        ran.append(cid)
    monkeypatch.setattr(service, "process_now", fake_now)
    await service.process(42)
    assert ran == [42], "message must be processed inline when Temporal is down"
    assert orchestration.state["error"]


async def test_inline_is_the_default_path(monkeypatch):
    monkeypatch.setattr(settings, "orchestrator", "inline")
    ran = []

    async def fake_now(cid):
        ran.append(cid)
    monkeypatch.setattr(service, "process_now", fake_now)
    await service.process(5)
    assert ran == [5]


def test_workflows_and_activities_are_registered_definitions():
    assert hasattr(orchestration.ProcessConversationWorkflow, "__temporal_workflow_definition")
    assert hasattr(orchestration.ApprovalExpiryWorkflow, "__temporal_workflow_definition")
    assert hasattr(orchestration.process_conversation_activity, "__temporal_activity_definition")


async def _live_conv(client, tag):
    sup = await tok(client, "supervisor")
    for a in (await client.get("/approvals", headers=sup)).json():
        if a["status"] == "Approved":
            await client.post(f"/approvals/{a['id']}/decision", headers=sup, json={"decision": "revoke"})
    io, sup, case = await setup_case(client, tag)
    await client.post("/sim/message", json={"session": tag, "text": "hello, invest with us"})

    async def ready():
        d = await conv_by_session(client, io, tag)
        return d if d and any(m["direction"] == "out" for m in d["messages"]) else None
    return io, sup, await wait_for(ready)


async def test_expired_approval_ends_the_engagement(client):
    io, sup, d = await _live_conv(client, "exp1")
    cid, aid = d["conversation"]["id"], d["conversation"]["approval_id"]
    assert await service.expire_approval(aid) == 0, "not due yet"
    async with Session() as s:
        ap = await s.get(Approval, aid)
        ap.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await s.commit()
    assert await service.expire_due_approvals() >= 1
    d2 = await conv_by_session(client, io, "exp1")
    assert d2["conversation"]["state"] == "Completed" and "expired" in d2["conversation"]["state_reason"].lower()
    assert (await client.get("/audit/verify", headers=io)).json()["ok"] is True
    async with Session() as s:
        assert (await s.get(Approval, aid)).status == "Expired"


async def test_startup_recovery_answers_a_stranded_message(client):
    io, sup, d = await _live_conv(client, "rec1")
    cid = d["conversation"]["id"]
    async with Session() as s:  # simulate a crash: a message arrived but was never processed
        from app.models import Message
        from app.service import msg_hash
        ts = datetime.now(timezone.utc)
        s.add(Message(conversation_id=cid, external_msg_id="rec-x", direction="in", sender_type="suspect", text="pay to rec.q@oksbi", raw_json={}, sent_at=ts,
                      delivery_status="received", sha256=msg_hash(cid, "in", "pay to rec.q@oksbi", ts.isoformat(), "rec-x")))
        await s.commit()
    out = await service.recover()
    assert out["reprocessed"] >= 1

    async def done():
        dd = await conv_by_session(client, io, "rec1")
        return dd if dd and any(i["value"] == "rec.q@oksbi" for i in dd["indicators"]) else None
    assert await wait_for(done), "the stranded message should be processed after recovery"
