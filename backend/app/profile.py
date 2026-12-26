"""Evidence-linked suspect account profile (the "Profiling and Reporting Agent" output).
Built only from stored records. Every item carries the message it came from. It is investigative intelligence, never an identification of a person."""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AgentNote, Case, Conversation, Finding, Indicator, Link, Message, PlatformAccount

GROUPS = {
    "names": {"name", "alias"},
    "contact": {"phone", "email", "handle"},
    "financial": {"upi", "bank_account", "ifsc", "wallet"},
    "web": {"url", "domain"},
    "locations": {"location"},
    "other": {"organisation", "product", "scheme"},
}
DISCLAIMER = "Investigative intelligence for human verification. It does not identify an individual, and shared identifiers do not prove that accounts belong to one person."


def _item(i: Indicator, sha: str) -> dict:
    return {"id": i.id, "type": i.type, "value": i.value, "label": i.label, "review": i.review_status, "message_id": i.message_id, "source_sha256": sha, "quote": i.quote}


def _chunks(xs: list, n: int = 400):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


async def build(s: AsyncSession, conv: Conversation) -> dict:
    return (await build_many(s, [conv]))[0]


async def build_many(s: AsyncSession, convs: list[Conversation]) -> list[dict]:
    """Profiles for many conversations with a fixed number of queries (not a handful per conversation)."""
    if not convs:
        return []
    ids = [c.id for c in convs]
    accts = {a.id: a for a in (await s.execute(select(PlatformAccount))).scalars()}
    cases = {c.id: c for c in (await s.execute(select(Case).where(Case.id.in_({c.case_id for c in convs if c.case_id})))).scalars()} if any(c.case_id for c in convs) else {}

    inds_by: dict[int, list[Indicator]] = defaultdict(list)
    msgs_by: dict[int, dict[int, str]] = defaultdict(dict)  # conversation -> {message id: sha256}
    finds_by: dict[int, list[Finding]] = defaultdict(list)
    goal_by: dict[int, str] = {}
    for part in _chunks(ids):
        for i in (await s.execute(select(Indicator).where(Indicator.conversation_id.in_(part)).order_by(Indicator.id))).scalars():
            inds_by[i.conversation_id].append(i)
        for mid, cid, sha in (await s.execute(select(Message.id, Message.conversation_id, Message.sha256).where(Message.conversation_id.in_(part)))).all():
            msgs_by[cid][mid] = sha
        for f in (await s.execute(select(Finding).where(Finding.conversation_id.in_(part)).order_by(Finding.id))).scalars():
            finds_by[f.conversation_id].append(f)
        for cid, goal in (await s.execute(select(AgentNote.conversation_id, AgentNote.next_goal).where(AgentNote.conversation_id.in_(part)).order_by(AgentNote.id))).all():
            goal_by[cid] = goal  # ordered by id, so the last one wins

    all_inds = {i.id: i for lst in inds_by.values() for i in lst}
    links: list[Link] = []
    for part in _chunks(list(all_inds)):
        links += list((await s.execute(select(Link).where(Link.indicator_a.in_(part) | Link.indicator_b.in_(part)))).scalars())
    links = list({l.id: l for l in links}.values())
    other_ids = {x for l in links for x in (l.indicator_a, l.indicator_b)} - set(all_inds)
    others: dict[int, Indicator] = dict(all_inds)
    for part in _chunks(list(other_ids)):
        for i in (await s.execute(select(Indicator).where(Indicator.id.in_(part)))).scalars():
            others[i.id] = i
    oconv_ids = {i.conversation_id for i in others.values()}
    oconvs = {c.id: c for c in convs}
    missing = list(oconv_ids - set(oconvs))
    for part in _chunks(missing):
        for c in (await s.execute(select(Conversation).where(Conversation.id.in_(part)))).scalars():
            oconvs[c.id] = c
    miss_cases = {c.case_id for c in oconvs.values() if c.case_id} - set(cases)
    if miss_cases:
        for c in (await s.execute(select(Case).where(Case.id.in_(miss_cases)))).scalars():
            cases[c.id] = c

    return [_assemble(c, accts, cases, inds_by[c.id], msgs_by[c.id], finds_by[c.id], goal_by.get(c.id, ""), links, others, oconvs) for c in convs]


def _assemble(conv, accts, cases, inds, msgs, finds, next_goal, all_links, others, oconvs) -> dict:
    acct = accts.get(conv.platform_account_id)
    case = cases.get(conv.case_id) if conv.case_id else None
    sha = lambda i: msgs.get(i.message_id, "")  # noqa: E731

    groups = {g: [_item(i, sha(i)) for i in inds if i.type in kinds] for g, kinds in GROUPS.items()}

    # other conversations connected through a shared or similar identifier (never merged; the investigator decides)
    mine = {i.id: i for i in inds}
    associated = []
    for l in sorted((l for l in all_links if l.indicator_a in mine or l.indicator_b in mine), key=lambda l: l.id):
        own_id, other_id = (l.indicator_a, l.indicator_b) if l.indicator_a in mine else (l.indicator_b, l.indicator_a)
        other = others[other_id]
        oconv = oconvs[other.conversation_id]
        oacct = accts.get(oconv.platform_account_id)
        ocase = cases.get(oconv.case_id) if oconv.case_id else None
        associated.append({"link_id": l.id, "strength": l.strength, "score": l.score, "decision": l.decision, "reason": l.reason, "shared_type": mine[own_id].type,
                           "shared_value": mine[own_id].value, "conversation_id": oconv.id, "platform": oacct.platform if oacct else None, "display_name": oconv.display_name,
                           "case": ocase.reference if ocase else None})

    contradictions = [{"text": f.text, "evidence_message_ids": f.evidence_message_ids} for f in finds if f.type == "contradiction"]
    significant = [{"type": f.type, "severity": f.severity, "text": f.text, "evidence_message_ids": f.evidence_message_ids}
                   for f in finds if f.type in {"fraud_pattern", "contradiction", "alert", "injection", "guard_block"}]

    have = {i.type for i in inds if i.label == "observed"}
    unresolved = []
    if not groups["financial"]:
        unresolved.append("No payment identifier disclosed yet")
    if "phone" not in have:
        unresolved.append("No phone number disclosed yet")
    if not groups["web"]:
        unresolved.append("No website or domain disclosed yet")
    if not groups["names"]:
        unresolved.append("No name or alias stated yet")
    if not groups["locations"]:
        unresolved.append("No claimed location yet")
    unresolved += [f"Open contradiction: {c['text']}" for c in contradictions]
    if next_goal:
        unresolved.append(f"Agent's next question: {next_goal}")

    counts = {"Pending": 0, "Accepted": 0, "Rejected": 0}
    for i in inds:
        counts[i.review_status] = counts.get(i.review_status, 0) + 1
    total = len(inds)
    if not total:
        verification = "Nothing to verify yet"
    elif counts["Accepted"] == 0 and counts["Rejected"] == 0:
        verification = "Unverified (all items pending investigator review)"
    elif counts["Pending"] == 0:
        verification = "Reviewed by investigator"
    else:
        verification = f"Partly reviewed ({counts['Accepted']} accepted, {counts['Rejected']} rejected, {counts['Pending']} pending)"

    return {
        "conversation_id": conv.id, "case_id": conv.case_id, "case_reference": case.reference if case else None, "platform": acct.platform if acct else None,
        "account_identifier": conv.external_id, "display_name": conv.display_name, "state": conv.state, "fraud_type": conv.suggested_fraud_type,
        "fraud_evidence_message_ids": next((f.evidence_message_ids for f in finds if f.type == "fraud_pattern"), []),
        "groups": groups, "associated_accounts": associated, "contradictions": contradictions, "significant_findings": significant,
        "unresolved": unresolved, "verification": verification, "review_counts": counts, "indicator_count": total,
        "message_count": len(msgs), "disclaimer": DISCLAIMER,
    }
