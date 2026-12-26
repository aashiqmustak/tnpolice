"""LLM observability through Langfuse (self-hosted by default).
- Off unless LANGFUSE_HOST and both keys are set.
- Refuses Langfuse Cloud unless LANGFUSE_ALLOW_CLOUD=true, because the problem statement restricts third-party processing of case data.
- Sends only what the model already saw: the privacy-shielded text. Identifiers appear as placeholders such as [UPI_1].
- Fire-and-forget: a Langfuse outage can never delay or break a conversation."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

import httpx

from . import extract
from .config import settings

log = logging.getLogger("sentinel.observe")
_client_factory = lambda: httpx.AsyncClient(timeout=5)  # noqa: E731  (replaced in tests)
_pending: set[asyncio.Task] = set()


def _is_cloud(host: str) -> bool:
    return "langfuse.com" in host.lower()


def status() -> dict:
    host = settings.langfuse_host
    if not (host and settings.langfuse_public_key and settings.langfuse_secret_key):
        return {"enabled": False, "reason": "not configured"}
    if _is_cloud(host) and not settings.langfuse_allow_cloud:
        return {"enabled": False, "reason": "Langfuse Cloud refused: set LANGFUSE_ALLOW_CLOUD=true only with synthetic data, or self-host"}
    return {"enabled": True, "host": host, "self_hosted": not _is_cloud(host)}


def enabled() -> bool:
    return status()["enabled"]


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def build_batch(*, conversation_id: int, case_ref: str | None, model: str, mode: str, input_text: str, output_text: str, started: datetime, ended: datetime,
                guard_action: str, guard_rule: str, confidence: float | None, intent: str) -> list[dict]:
    trace_id, gen_id = uuid.uuid4().hex, uuid.uuid4().hex
    now = _iso(ended)
    shield = lambda t: extract.shield(t)[0]  # noqa: E731  (defence in depth: never ship a raw identifier)
    inp, out = shield(input_text), shield(output_text)
    meta = {"case": case_ref, "conversation_id": conversation_id, "llm_mode": mode, "intent": intent}
    return [
        {"id": uuid.uuid4().hex, "type": "trace-create", "timestamp": now,
         "body": {"id": trace_id, "name": "honeypot-reply", "sessionId": f"conversation-{conversation_id}", "input": inp, "output": out, "metadata": meta,
                  "tags": ["sentinel", mode]}},
        {"id": uuid.uuid4().hex, "type": "generation-create", "timestamp": now,
         "body": {"id": gen_id, "traceId": trace_id, "name": "converse", "model": model, "startTime": _iso(started), "endTime": _iso(ended), "input": inp, "output": out,
                  "metadata": meta}},
        {"id": uuid.uuid4().hex, "type": "score-create", "timestamp": now,
         "body": {"id": uuid.uuid4().hex, "traceId": trace_id, "name": "policy_guard_allowed", "value": 1 if guard_action == "allow" else 0,
                  "comment": f"{guard_action} {guard_rule}".strip()}},
        *([{"id": uuid.uuid4().hex, "type": "score-create", "timestamp": now,
            "body": {"id": uuid.uuid4().hex, "traceId": trace_id, "name": "agent_confidence", "value": float(confidence)}}] if confidence is not None else []),
    ]


async def _post(batch: list[dict]) -> None:
    try:
        async with _client_factory() as c:
            r = await c.post(f"{settings.langfuse_host}/api/public/ingestion", json={"batch": batch}, auth=(settings.langfuse_public_key, settings.langfuse_secret_key))
            if r.status_code >= 300:
                log.warning("Langfuse rejected the batch: HTTP %s", r.status_code)
    except Exception as e:  # noqa: BLE001  tracing must never break the pipeline
        log.warning("Langfuse unreachable (%s); continuing without tracing", type(e).__name__)


def record_reply(**kw) -> None:
    """Queue one trace (generation + guard score) for a reply. Live model calls only; the mock is not an LLM call."""
    if kw.get("mode") == "mock" or not enabled():
        return
    t = asyncio.create_task(_post(build_batch(**kw)))
    _pending.add(t)
    t.add_done_callback(_pending.discard)


async def flush() -> None:
    if _pending:
        await asyncio.gather(*list(_pending), return_exceptions=True)
