"""Hash-chained audit log: each row's hash covers the previous row's hash."""
import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AuditLog

GENESIS = "0" * 64


def compute_hash(prev: str, actor: str, action: str, target: str, details: dict, time: str) -> str:
    body = json.dumps(
        {"p": prev, "a": actor, "ac": action, "t": target, "d": details, "ts": time},
        sort_keys=True, separators=(",", ":"), default=str,
    )
    return hashlib.sha256(body.encode()).hexdigest()


async def log(session: AsyncSession, actor: str, action: str, target: str = "", details: dict | None = None) -> AuditLog:
    details = details or {}
    if session.get_bind().dialect.name == "postgresql":  # one writer at a time until commit, or the chain forks
        await session.execute(text("SELECT pg_advisory_xact_lock(727100)"))
    last = (await session.execute(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))).scalar_one_or_none()
    prev = last.hash if last else GENESIS
    ts = datetime.now(timezone.utc).isoformat()
    row = AuditLog(actor=actor, action=action, target=target, details=details, time=ts,
                   previous_hash=prev, hash=compute_hash(prev, actor, action, target, details, ts))
    session.add(row)
    await session.flush()
    return row


async def verify(session: AsyncSession) -> dict:
    rows = (await session.execute(select(AuditLog).order_by(AuditLog.id))).scalars().all()
    prev = GENESIS
    for r in rows:
        expected = compute_hash(r.previous_hash, r.actor, r.action, r.target, r.details, r.time)
        if r.previous_hash != prev:
            return {"ok": False, "checked": len(rows), "broken_at": r.id, "reason": "previous_hash does not match the preceding row (a row was removed or reordered)"}
        if r.hash != expected:
            return {"ok": False, "checked": len(rows), "broken_at": r.id, "reason": "row content does not match its hash (the row was edited)"}
        prev = r.hash
    return {"ok": True, "checked": len(rows), "head": prev}
