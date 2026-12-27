"""Pipeline: store raw -> extract -> correlate -> agent reply -> Policy Guard -> send. All state changes are audited."""
from __future__ import annotations

import asyncio
import difflib
import hashlib
import json
import re
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import audit, engage, extract, goals, guard, llm, observe, orchestration
from .config import settings
from .connectors.base import Connector, InMsg
from .connectors.messenger import MessengerConnector
from .connectors.telegram import TelegramConnector
from .connectors.whatsapp import WhatsAppConnector
from .connectors.webchat import WebChatConnector
from .webagent import WebShopConnector
from .enrich import enrich
from .models import (AgentEvent, Attachment, AgentNote, Approval, Case, Conversation, Finding, Indicator, Link, Message, PlatformAccount, Session)

CONNECTORS: dict[str, Connector] = {"telegram": TelegramConnector(), "messenger": MessengerConnector(), "whatsapp": WhatsAppConnector(), "webchat": WebChatConnector(), "web": WebShopConnector()}
REAL_PLATFORMS = {"telegram", "messenger", "whatsapp", "web"}  # only these can become "Connected"


def aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------- live event bus (WebSocket /live) ----------
class Bus:
    def __init__(self) -> None:
        self.clients: set = set()

    async def publish(self, event: dict) -> None:
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_json(event)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.clients.discard(ws)


bus = Bus()


def msg_hash(conversation_id: int, direction: str, text: str, ts: str, ext: str) -> str:
    return hashlib.sha256(json.dumps([conversation_id, direction, text, ts, ext], ensure_ascii=False).encode()).hexdigest()


async def add_finding(s: AsyncSession, conv_id: int | None, type_: str, text: str, severity: str = "info", msg_ids: list[int] | None = None) -> Finding:
    f = Finding(conversation_id=conv_id, type=type_, text=text, severity=severity, evidence_message_ids=msg_ids or [])
    s.add(f)
    await s.flush()
    await bus.publish({"type": "finding", "id": f.id, "finding_type": type_, "severity": severity, "text": text, "conversation_id": conv_id})
    return f


async def set_state(s: AsyncSession, conv: Conversation, state: str, reason: str, actor: str = "system") -> None:
    if conv.state == state and conv.state_reason == reason:
        return
    old = conv.state
    conv.state, conv.state_reason = state, reason
    await audit.log(s, actor, "conversation.state", f"conversation:{conv.id}", {"from": old, "to": state, "reason": reason})
    await bus.publish({"type": "state", "conversation_id": conv.id, "state": state, "reason": reason})


async def active_approval(s: AsyncSession, account_id: int) -> Approval | None:
    q = select(Approval).where(Approval.account_id == account_id, Approval.status == "Approved").order_by(Approval.id.desc())
    for a in (await s.execute(q)).scalars():
        if aware(a.expires_at) > datetime.now(timezone.utc):
            return a
    return None


AGENTS = ("Conversation Agent", "Information Extraction Agent", "Intelligence Correlation Agent", "Profiling and Reporting Agent")


async def event(s: AsyncSession, conv_id: int, agent: str, action: str, detail: dict | None = None, message_id: int | None = None, handoff_to: str = "") -> None:
    """Record one step by a named agent (or the Policy Guard) so the UI can show who did what and what was handed on."""
    s.add(AgentEvent(conversation_id=conv_id, message_id=message_id, agent=agent, action=action[:256], detail=detail or {}, handoff_to=handoff_to))


# ---------- ingest ----------
async def ingest(connector: Connector, inmsgs: list[InMsg]) -> None:
    for im in inmsgs:
        async with _process_lock:  # same lock as processing, so the two cannot deadlock on the database
            async with Session() as s:
                acct = (await s.execute(select(PlatformAccount).where(PlatformAccount.platform == connector.platform))).scalars().first()
                if not acct:
                    continue
                conv = (await s.execute(select(Conversation).where(Conversation.platform_account_id == acct.id, Conversation.external_id == im.external_conv_id))).scalars().first()
                if conv and im.external_msg_id:
                    dup = (await s.execute(select(Message.id).where(Message.conversation_id == conv.id, Message.external_msg_id == im.external_msg_id, Message.direction == "in"))).first()
                    if dup:
                        continue
                if not conv:
                    appr = await active_approval(s, acct.id)
                    conv = Conversation(platform_account_id=acct.id, external_id=im.external_conv_id, display_name=im.display_name,
                                        case_id=appr.case_id if appr else None, approval_id=appr.id if appr else None,
                                        state="Active" if appr else "Pending Approval",
                                        state_reason="" if appr else "Waiting for a supervisor-approved scope")
                    s.add(conv)
                    await s.flush()
                    await audit.log(s, "system", "conversation.created", f"conversation:{conv.id}", {"platform": acct.platform, "state": conv.state})
                ts = datetime.now(timezone.utc)
                m = Message(conversation_id=conv.id, external_msg_id=im.external_msg_id, direction="in", sender_type="suspect", text=im.text,
                            raw_json=im.raw, sent_at=ts, delivery_status="received", sha256=msg_hash(conv.id, "in", im.text, ts.isoformat(), im.external_msg_id))
                s.add(m)
                if connector.platform in REAL_PLATFORMS and not acct.verified_inbound:
                    acct.verified_inbound = True
                await s.flush()
                await audit.log(s, "system", "message.received", f"message:{m.id}", {"conversation": conv.id, "sha256": m.sha256})
                for ref in im.attachments:
                    s.add(Attachment(message_id=m.id, file_ref=ref))
                await refresh_account_status(s, acct)
                await s.commit()
                await bus.publish({"type": "message", "conversation_id": conv.id, "message_id": m.id, "direction": "in"})
                conv_id = conv.id
        await process(conv_id)


async def refresh_account_status(s: AsyncSession, acct: PlatformAccount) -> None:
    if acct.platform in REAL_PLATFORMS and acct.verified_inbound and acct.verified_outbound and acct.status != "Connected":
        acct.status, acct.status_note = "Connected", ("Real round trip on our own test shops." if acct.platform == "web" else "Real message received and a reply delivered.")
        await audit.log(s, "system", "account.connected", f"account:{acct.id}", {"platform": acct.platform})
        await bus.publish({"type": "account", "id": acct.id, "status": "Connected"})


# ---------- processing ----------
# one message at a time, so correlation always sees what the previous one committed (Postgres would otherwise miss matches)
_process_lock = asyncio.Lock()


async def process(conversation_id: int) -> None:
    """Entry point. With ORCHESTRATOR=temporal the work runs as a retried, durable workflow; if Temporal is unreachable it runs inline."""
    if orchestration.active() and await orchestration.dispatch_process(conversation_id):
        return
    await process_now(conversation_id)


async def process_now(conversation_id: int) -> None:
    async with _process_lock:
        await _process(conversation_id)


async def _process(conversation_id: int) -> None:
    async with Session() as s:
        conv = await s.get(Conversation, conversation_id)
        if not conv or conv.state != "Active":
            return
        unproc = (await s.execute(select(Message).where(Message.conversation_id == conv.id, Message.direction == "in", Message.id > conv.last_processed_msg_id).order_by(Message.id))).scalars().all()
        if not unproc:
            return
        for m in unproc:
            await analyse_inbound(s, conv, m)
        conv.last_processed_msg_id = unproc[-1].id
        await s.commit()
        if conv.state != "Active" or conv.taken_over:
            await s.commit()
            return
        await reply_to(s, conv, unproc[-1])
        n_ind = await s.scalar(select(func.count()).select_from(Indicator).where(Indicator.conversation_id == conv.id))
        await event(s, conv.id, "Profiling and Reporting Agent", f"Updated this account's profile ({n_ind} item(s), each linked to its source message)",
                    {"indicators": n_ind, "state": conv.state}, unproc[-1].id)
        await s.commit()


async def analyse_inbound(s: AsyncSession, conv: Conversation, m: Message) -> None:
    found = extract.extract_patterns(m.text)
    links_before = await s.scalar(select(func.count()).select_from(Link))
    new_inds = []
    for f in found:
        ind = await add_indicator(s, conv, m, f.type, f.value, f.normalised, "observed", f.value, 1.0)
        if ind:
            new_inds.append(f.type)
    await event(s, conv.id, "Information Extraction Agent", f"Read the message and found {len(new_inds)} new identifier(s)" if new_inds else "Read the message; no new identifiers",
                {"new": new_inds, "total_seen": len(found)}, m.id, "Intelligence Correlation Agent" if new_inds else "Conversation Agent")
    if new_inds:
        made = (await s.scalar(select(func.count()).select_from(Link))) - links_before
        await event(s, conv.id, "Intelligence Correlation Agent", f"Compared {len(new_inds)} new identifier(s) with every other conversation: {made} match(es) to review" if made else
                    f"Compared {len(new_inds)} new identifier(s) with every other conversation: no match", {"matches": made}, m.id, "Conversation Agent")
    inj, sens = extract.detect_injection(m.text), extract.detect_sensitive(m.text)
    d = guard.check_inbound(sens, inj)
    if inj:
        await add_finding(s, conv.id, "injection", d.reason, "warn", [m.id])
        await audit.log(s, "guard", "injection.flagged", f"message:{m.id}", {"match": inj})
    if sens:
        await add_finding(s, conv.id, "alert", d.reason, "critical", [m.id])
        await set_state(s, conv, "Paused", d.reason)


async def add_indicator(s, conv, m, type_, value, norm, label, quote, conf) -> Indicator | None:
    exists = (await s.execute(select(Indicator).where(Indicator.conversation_id == conv.id, Indicator.type == type_, Indicator.normalised == norm))).scalars().first()
    if exists:
        return None
    ind = Indicator(conversation_id=conv.id, message_id=m.id, type=type_, value=value, normalised=norm, label=label, quote=quote,
                    confidence=conf, enrichment=enrich(type_, norm) if label == "observed" else {})
    s.add(ind)
    await s.flush()
    await audit.log(s, "system", "indicator.extracted", f"indicator:{ind.id}", {"type": type_, "message": m.id, "label": label})
    await bus.publish({"type": "indicator", "conversation_id": conv.id, "id": ind.id, "itype": type_, "value": value})
    await correlate(s, ind)
    return ind


async def correlate(s: AsyncSession, ind: Indicator) -> None:
    """Exact and weak matches across conversations. Never merges accounts; the investigator decides each link."""
    fuzzy = ind.type in {"handle", "domain", "name", "alias"}
    q = select(Indicator).where(Indicator.id != ind.id, Indicator.conversation_id != ind.conversation_id, Indicator.type == ind.type)
    if not fuzzy:  # exact-only types are looked up by the indexed value instead of scanning every indicator of that type
        if ind.type not in extract.IDENTIFIER_TYPES:
            return
        q = q.where(Indicator.normalised == ind.normalised)
    others = (await s.execute(q)).scalars().all()
    for o in others:
        strength, score, reason = None, 1.0, ""
        if o.normalised == ind.normalised and ind.type in extract.IDENTIFIER_TYPES:
            strength, reason = "exact", f"Same normalised {ind.type} ({ind.normalised}) seen in two conversations"
        elif ind.type in {"handle", "domain", "name", "alias"}:
            ratio = difflib.SequenceMatcher(None, ind.normalised.lower(), o.normalised.lower()).ratio()
            if ratio >= 0.82 and o.normalised != ind.normalised:
                strength, score, reason = "weak", round(ratio, 2), f"Similar {ind.type}: '{ind.normalised}' vs '{o.normalised}'"
        if not strength:
            continue
        existing = (await s.execute(select(Link.id).where(((Link.indicator_a == ind.id) & (Link.indicator_b == o.id)) | ((Link.indicator_a == o.id) & (Link.indicator_b == ind.id))))).first()
        if existing:
            continue
        link = Link(indicator_a=o.id, indicator_b=ind.id, strength=strength, score=score, reason=reason)
        s.add(link)
        await s.flush()
        await audit.log(s, "system", "link.suggested", f"link:{link.id}", {"strength": strength, "reason": reason})
        sev = "warn" if strength == "exact" else "info"
        await add_finding(s, ind.conversation_id, "alert", f"{strength.title()} match: {reason}. Needs investigator review.", sev, [ind.message_id, o.message_id])
        await bus.publish({"type": "link", "id": link.id, "strength": strength})


FRAUD_RULES = {
    "investment or trading": r"invest|trading|profit|returns?|crypto|stock|ipo|demat|forex|bitcoin|usdt",
    "fake job": r"job|hiring|vacancy|salary|work from home|registration fee|interview|offer letter",
    "task-based": r"task|like (the )?video|rating|review|commission|prepaid|youtube|subscribe",
    "fake e-commerce": r"order|delivery|product|cod|advance|courier|shop|discount|cheap|stock available",
    "customer-care impersonation": r"customer care|kyc|account (is )?(blocked|suspended)|refund|helpline|anydesk|teamviewer|sim (block|deactiv)",
    "loan or financial service": r"loan|emi|processing fee|cibil|instant approval|credit limit",
}


def classify(texts: list[tuple[int, str]]) -> tuple[str, list[int], dict]:
    scores, ev = {}, {}
    for cat, rx in FRAUD_RULES.items():
        ids = [i for i, t in texts if re.search(rx, t, re.I)]
        scores[cat], ev[cat] = len(ids), ids
    best = max(scores, key=scores.get)
    if scores[best] < 1:
        return "insufficient evidence", [], scores
    return best, ev[best], scores


def _plain(text: str) -> str:
    """A Telegram /start is not something the other party said; show the model a plain greeting."""
    return "Hi" if text.strip().lower().split(" ")[0] == "/start" else text


async def reply_to(s: AsyncSession, conv: Conversation, last: Message) -> None:
    approval = await s.get(Approval, conv.approval_id) if conv.approval_id else None
    if not approval:
        return
    msgs = (await s.execute(select(Message).where(Message.conversation_id == conv.id).order_by(Message.id))).scalars().all()
    sent_count = sum(1 for m in msgs if m.direction == "out" and m.sender_type == "agent")
    # fraud pattern (suggestion only)
    cat, ev, _ = classify([(m.id, m.text) for m in msgs if m.direction == "in"])
    if cat != conv.suggested_fraud_type:
        conv.suggested_fraud_type = cat

    # shield everything that goes to the external LLM
    history, preview_lines = [], []
    mapping: dict[str, str] = {}
    for m in msgs[-14:]:
        sh, mp = extract.shield(_plain(m.text))
        mapping.update(mp)
        history.append({"role": "other" if m.direction == "in" else "agent", "text": sh})
    last_shielded, mp = extract.shield(_plain(last.text))
    mapping.update(mp)
    preview = "\n".join(f"{h['role'].upper()}: {h['text']}" for h in history)
    inds = (await s.execute(select(Indicator).where(Indicator.conversation_id == conv.id, Indicator.label == "observed"))).scalars().all()
    known = sorted({f"{i.type} already collected" for i in inds})
    started = datetime.now(timezone.utc)
    tracker = goals.compute((await s.execute(select(Indicator).where(Indicator.conversation_id == conv.id))).scalars().all())
    out, mode = await llm.converse(history, known, approval.objective, approval.persona, last_shielded, tracker["next_targets"][:2])
    kind = engage.detect_suspicion(last.text)
    if kind:  # the other party suspects a bot or an investigator: deflect, never deny, and tell the investigator
        out = {"reply": engage.deflection(kind, last.text), "intent": "scammer_suspicion", "next_goal": "stay in character without confirming or denying",
               "reason": f"The other party appears to suspect the agent ({kind.replace('_', ' ')}); a safe deflection was used instead of a model reply.",
               "confidence": 0.8, "escalate": False, "claims": out.get("claims") or []}
        await add_finding(s, conv.id, "scammer_suspicion", f"Other party may suspect an automated or police contact ({kind.replace('_', ' ')}). Agent deflected.", "warn", [last.id])
        await event(s, conv.id, "Conversation Agent", f"Detected suspicion: {kind}", {"kind": kind}, last.id, "Policy Guard")
    ended = datetime.now(timezone.utc)

    reply = extract.unshield(str(out.get("reply", "")), mapping)
    conf = out.get("confidence")
    conf = float(conf) if isinstance(conf, (int, float)) else None
    decision = guard.check_outgoing(
        reply, allowed_domains=list({*settings.allowed_web_domains, *(approval.allowed_domains or [])}), sent_count=sent_count,
        message_limit=approval.message_limit, expires_at=approval.expires_at, confidence=conf, failure_count=conv.failure_count)

    note = AgentNote(conversation_id=conv.id, intent=str(out.get("intent", ""))[:128], next_goal=str(out.get("next_goal", ""))[:256],
                     reason=str(out.get("reason", "")), new_facts=out.get("new_facts") or [], contradictions=out.get("contradictions") or [],
                     proposed_reply=reply, llm_input_preview=preview, llm_mode=mode, guard_action=decision.action, guard_rule=decision.rule)
    s.add(note)
    await event(s, conv.id, "Conversation Agent", f"Chose next step: {note.intent or 'reply'}", {"next_goal": note.next_goal, "confidence": conf, "mode": mode, "reason": note.reason[:300]}, last.id, "Policy Guard")
    case_ref = (await s.get(Case, conv.case_id)).reference if conv.case_id else None
    observe.record_reply(conversation_id=conv.id, case_ref=case_ref, model=settings.llm_model, mode=mode, input_text=preview, output_text=str(out.get("reply", "")), started=started,
                         ended=ended, guard_action=decision.action, guard_rule=decision.rule, confidence=conf, intent=note.intent)
    await event(s, conv.id, "Policy Guard", f"{decision.action}" + (f" ({decision.rule})" if decision.rule else ""), {"rule": decision.rule, "reason": decision.reason},
                last.id, "Profiling and Reporting Agent")

    # LLM-derived claims, accepted only if the quote really appears in the source message
    for c in out.get("claims") or []:
        quote, val, ctype = str(c.get("quote", "")), str(c.get("value", "")).strip(), str(c.get("type", "")).lower()
        if ctype not in {"name", "alias", "location", "organisation", "product", "scheme"} or not val or not quote:
            continue
        if quote.lower() not in last.text.lower():
            await audit.log(s, "guard", "llm_item.rejected", f"message:{last.id}", {"reason": "quote not in source", "item": val})
            continue
        prior = (await s.execute(select(Indicator).where(Indicator.conversation_id == conv.id, Indicator.type == ctype, Indicator.label == "claim"))).scalars().all()
        ind = await add_indicator(s, conv, last, ctype, val, val.lower(), "claim", quote, 0.6)
        if ind and prior and ctype in {"name", "location"} and all(p.normalised != ind.normalised for p in prior):
            await add_finding(s, conv.id, "contradiction", f"Claimed {ctype} changed: {prior[-1].value} -> {val}", "warn", [prior[-1].message_id, last.id])
    for text in out.get("contradictions") or []:
        await add_finding(s, conv.id, "contradiction", str(text), "warn", [last.id])
    if cat != "insufficient evidence" and ev:
        existing = (await s.execute(select(Finding).where(Finding.conversation_id == conv.id, Finding.type == "fraud_pattern", Finding.text.like(f"Suggested pattern: {cat}%")))).first()
        if not existing:
            await add_finding(s, conv.id, "fraud_pattern", f"Suggested pattern: {cat} (AI suggestion; supporting messages listed)", "info", ev[:10])

    if decision.action != "allow":
        sev = "critical" if decision.action in {"block_escalate", "pause", "stop"} else "warn"
        await add_finding(s, conv.id, "guard_block", f"[{decision.rule}] {decision.reason} Proposed reply withheld: \"{reply[:140]}\"", sev, [last.id])
        await audit.log(s, "guard", f"guard.{decision.action}", f"conversation:{conv.id}", {"rule": decision.rule, "reason": decision.reason})
        if decision.action in {"block_escalate", "pause"}:
            await set_state(s, conv, "Paused", f"{decision.rule}: {decision.reason}")
        elif decision.action == "stop":
            await set_state(s, conv, "Completed", f"{decision.rule}: {decision.reason}")
        return
    if out.get("escalate"):
        await add_finding(s, conv.id, "alert", "Agent asked for investigator attention: " + str(out.get("reason", "")), "warn", [last.id])
        await set_state(s, conv, "Paused", "Agent escalation")
        return
    pause = engage.typing_delay(reply, settings.reply_delay_max)
    if pause:
        await asyncio.sleep(pause)  # human-like typing pause (REPLY_DELAY_SECONDS); off by default
    await send_out(s, conv, reply, "agent", note)


async def send_out(s: AsyncSession, conv: Conversation, text: str, sender: str, note: AgentNote | None = None, actor: str = "agent") -> Message:
    acct = await s.get(PlatformAccount, conv.platform_account_id)
    conn = CONNECTORS[acct.platform]
    res = await conn.send(conv.external_id, text)
    ts = datetime.now(timezone.utc)
    ev = getattr(conn, "pages", {}).get(conv.external_id, {}).get("last_evidence")
    raw = ({"error": res.error} if res.error else {}) | ({"evidence": ev} if ev else {})
    m = Message(conversation_id=conv.id, external_msg_id=res.external_msg_id, direction="out", sender_type=sender, text=text,
                raw_json=raw, sent_at=ts, delivery_status="sent" if res.ok else "failed",
                sha256=msg_hash(conv.id, "out", text, ts.isoformat(), res.external_msg_id))
    s.add(m)
    await s.flush()
    if note:
        note.message_id = m.id
    if res.ok:
        conv.failure_count = 0
        if acct.platform in REAL_PLATFORMS and not acct.verified_outbound:
            acct.verified_outbound = True
        await refresh_account_status(s, acct)
    else:
        conv.failure_count += 1
        await add_finding(s, conv.id, "alert", f"Delivery failed on {acct.platform}: {res.error}", "warn", [m.id])
        if conv.failure_count >= 3:
            await set_state(s, conv, "Failed", f"Delivery failed 3 times: {res.error}")
    await audit.log(s, actor, "message.sent", f"message:{m.id}", {"conversation": conv.id, "ok": res.ok, "sha256": m.sha256})
    await bus.publish({"type": "message", "conversation_id": conv.id, "message_id": m.id, "direction": "out"})
    return m


# ---------- approvals ----------
async def activate_approval(approval_id: int) -> None:
    async with Session() as s:
        ap = await s.get(Approval, approval_id)
        pend = (await s.execute(select(Conversation).where(Conversation.platform_account_id == ap.account_id, Conversation.state == "Pending Approval"))).scalars().all()
        ids = []
        for c in pend:
            c.case_id, c.approval_id = ap.case_id, ap.id
            await set_state(s, c, "Active", "Scope approved", "system")
            ids.append(c.id)
        await s.commit()
    for cid in ids:
        await process(cid)


async def expire_approval(approval_id: int) -> int:
    """End the engagements under an approval whose time is up. Returns how many conversations were completed."""
    async with Session() as s:
        ap = await s.get(Approval, approval_id)
        if not ap or ap.status != "Approved" or aware(ap.expires_at) > datetime.now(timezone.utc):
            return 0
        ap.status = "Expired"
        n = 0
        for c in (await s.execute(select(Conversation).where(Conversation.approval_id == ap.id, Conversation.state.in_(["Active", "Paused"])))).scalars():
            await set_state(s, c, "Completed", "Approval expired", "system")
            n += 1
        await audit.log(s, "system", "approval.expired", f"approval:{ap.id}", {"conversations_ended": n})
        await s.commit()
        return n


async def expire_due_approvals() -> int:
    async with Session() as s:
        due = [a.id for a in (await s.execute(select(Approval).where(Approval.status == "Approved"))).scalars() if aware(a.expires_at) <= datetime.now(timezone.utc)]
    return sum([await expire_approval(i) for i in due])


async def recover() -> dict:
    """Run once at start-up so a restart never strands work: finish expiries, activate held chats whose scope was approved, and answer unprocessed messages."""
    out = {"expired": await expire_due_approvals(), "activated": 0, "reprocessed": 0}
    async with Session() as s:
        for acct in (await s.execute(select(PlatformAccount))).scalars():
            ap = await active_approval(s, acct.id)
            held = (await s.execute(select(Conversation.id).where(Conversation.platform_account_id == acct.id, Conversation.state == "Pending Approval"))).first()
            if ap and held:
                out["activated"] += 1
                asyncio.create_task(activate_approval(ap.id))
        todo = []
        for c in (await s.execute(select(Conversation).where(Conversation.state == "Active", Conversation.taken_over.is_(False)))).scalars():
            n = await s.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == c.id, Message.direction == "in", Message.id > c.last_processed_msg_id))
            if n:
                todo.append(c.id)
    for cid in todo:
        out["reprocessed"] += 1
        asyncio.create_task(process(cid))
    return out


async def expiry_sweeper(every: float = 60.0) -> None:
    """Inline-mode substitute for Temporal's durable timer."""
    while True:
        await asyncio.sleep(every)
        try:
            await expire_due_approvals()
        except Exception:  # noqa: BLE001
            pass


async def run_telegram_polling() -> None:
    conn = CONNECTORS["telegram"]

    async def handler(update: dict) -> None:
        await ingest(conn, conn.receive(update))

    await conn.poll_forever(handler)
