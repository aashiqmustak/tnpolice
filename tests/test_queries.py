"""Guards against the N+1 query pattern: query counts must not grow with the number of conversations."""
from contextlib import contextmanager

from sqlalchemy import event, select

from app import profile
from app.models import Conversation, Indicator, Session, engine
from app.service import correlate
from test_pipeline import client, setup_case, tok, wait_for  # noqa: F401  (client is a fixture)


@contextmanager
def count_queries():
    n = {"q": 0}

    def hook(conn, cursor, statement, params, context, executemany):  # noqa: ARG001
        n["q"] += 1
    event.listen(engine.sync_engine, "before_cursor_execute", hook)
    try:
        yield n
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", hook)


async def _make_chats(client, io, prefix, n):
    for k in range(n):
        await client.post("/sim/message", json={"session": f"{prefix}{k}", "text": f"pay {prefix}{k}@oksbi shared.z@oksbi call 9840012{k:03d}"})

    async def done():
        cvs = [c for c in (await client.get("/conversations", headers=io)).json() if c["external_id"].startswith(prefix)]
        return cvs if len(cvs) == n and all(c["indicators"] >= 2 for c in cvs) else None
    assert await wait_for(done, timeout=20)


async def _profile_queries():
    async with Session() as s:
        convs = (await s.execute(select(Conversation))).scalars().all()
        with count_queries() as n:
            out = await profile.build_many(s, list(convs))
    return n["q"], len(convs), out


async def test_profile_queries_do_not_grow_with_conversations(client):
    sup = await tok(client, "supervisor")
    for a in (await client.get("/approvals", headers=sup)).json():
        if a["status"] == "Approved":
            await client.post(f"/approvals/{a['id']}/decision", headers=sup, json={"decision": "revoke"})
    io, sup, case = await setup_case(client, "qa")
    await _make_chats(client, io, "qa", 2)
    q_small, n_small, _ = await _profile_queries()
    await _make_chats(client, io, "qb", 8)
    q_big, n_big, out = await _profile_queries()
    assert n_big >= n_small + 8
    assert q_big <= q_small + 2, f"query count grew with data: {q_small} -> {q_big} for {n_small} -> {n_big} conversations"
    assert q_big <= 14, f"{q_big} queries for {n_big} conversations"
    assert any(p["associated_accounts"] for p in out), "shared identifier should show up as a possible connection"


async def test_exact_correlation_uses_the_indexed_value(client):
    io = await tok(client, "io")
    async with Session() as s:
        ind = (await s.execute(select(Indicator).where(Indicator.type == "upi").limit(1))).scalars().first()
        with count_queries() as n:
            await correlate(s, ind)
        await s.rollback()
    assert n["q"] <= 3, f"correlate ran {n['q']} queries"
