"""Case report data, exports (HTML/PDF/CSV/XLSX) and Action Pack drafts. Everything is a lead, never proof."""
from __future__ import annotations

import csv
import hashlib
import html
import io
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import audit, profile as profile_mod
from .models import Case, Conversation, Finding, Indicator, Link, Message, PlatformAccount
from .service import aware, classify

IST_NOTE = "All times UTC (ISO 8601)."


async def case_data(s: AsyncSession, case_id: int) -> dict:
    case = await s.get(Case, case_id)
    convs = (await s.execute(select(Conversation).where(Conversation.case_id == case_id).order_by(Conversation.id))).scalars().all()
    cids = [c.id for c in convs]
    accts = {a.id: a for a in (await s.execute(select(PlatformAccount))).scalars()}
    msgs = (await s.execute(select(Message).where(Message.conversation_id.in_(cids)).order_by(Message.id))).scalars().all() if cids else []
    inds = (await s.execute(select(Indicator).where(Indicator.conversation_id.in_(cids)).order_by(Indicator.id))).scalars().all() if cids else []
    iids = [i.id for i in inds]
    links = (await s.execute(select(Link).where(Link.indicator_a.in_(iids) | Link.indicator_b.in_(iids)))).scalars().all() if iids else []
    finds = (await s.execute(select(Finding).where(Finding.conversation_id.in_(cids)).order_by(Finding.id))).scalars().all() if cids else []
    msg_by_id = {m.id: m for m in msgs}
    pattern, ev, scores = classify([(m.id, m.text) for m in msgs if m.direction == "in"])
    head = await audit.verify(s)
    profiles = await profile_mod.build_many(s, list(convs))
    return {"profiles": profiles,
        "case": case, "conversations": convs, "accounts": accts, "messages": msgs, "indicators": inds, "links": links, "findings": finds,
        "msg_by_id": msg_by_id, "pattern": pattern, "pattern_evidence": ev, "audit": head, "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def _ind_row(d: dict, i: Indicator) -> list:
    m = d["msg_by_id"].get(i.message_id)
    conv = next((c for c in d["conversations"] if c.id == i.conversation_id), None)
    plat = d["accounts"][conv.platform_account_id].platform if conv else ""
    return [i.id, i.type, i.value, i.normalised, i.label, i.review_status, round(i.confidence, 2), plat, i.conversation_id, i.message_id,
            m.sha256[:16] if m else "", aware(m.sent_at).isoformat(timespec="seconds") if m else "", i.quote]


IND_HEAD = ["Indicator ID", "Type", "Value", "Normalised", "Label", "Review status", "Confidence", "Platform", "Conversation", "Source message ID", "Msg SHA-256 (16)", "Message time", "Quoted text"]


def to_csv(d: dict) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(IND_HEAD)
    for i in d["indicators"]:
        w.writerow(_ind_row(d, i))
    return buf.getvalue().encode("utf-8-sig")


def to_xlsx(d: dict) -> bytes:
    wb = Workbook()
    hdr_fill, hdr_font = PatternFill("solid", fgColor="0B2545"), Font(color="FFFFFF", bold=True)

    def sheet(title, head, rows, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws.append(head)
        for c in ws[1]:
            c.fill, c.font = hdr_fill, hdr_font
        for r in rows:
            ws.append(r)
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(60, max(12, max(len(str(c.value or "")) for c in col) + 2))
        ws.freeze_panes = "A2"

    c = d["case"]
    sheet("Case", ["Field", "Value"], [["Reference", c.reference], ["Complaint ref", c.complaint_ref], ["NCRP ref", c.ncrp_ref], ["Category", c.category],
                                       ["Subject handle", c.subject_handle], ["Subject phone", c.subject_phone], ["Website URL", c.subject_url], ["Suggested fraud pattern (AI)", d["pattern"]],
                                       ["Audit chain intact", str(d["audit"].get("ok"))], ["Generated", d["generated"]],
                                       ["Note", "Every item is an investigative lead for human verification, not proof of identity."]], first=True)
    sheet("Indicators", IND_HEAD, [_ind_row(d, i) for i in d["indicators"]])
    sheet("Links", ["Link ID", "Strength", "Score", "Indicator A", "Indicator B", "Reason", "Decision"],
          [[l.id, l.strength, l.score, l.indicator_a, l.indicator_b, l.reason, l.decision] for l in d["links"]])
    sheet("Timeline", ["Message ID", "Conversation", "Time", "Direction", "Sender", "Delivery", "SHA-256", "Text"],
          [[m.id, m.conversation_id, aware(m.sent_at).isoformat(timespec="seconds"), m.direction, m.sender_type, m.delivery_status, m.sha256, m.text] for m in d["messages"]])
    sheet("Findings", ["ID", "Type", "Severity", "Text", "Evidence messages"], [[f.id, f.type, f.severity, f.text, ",".join(map(str, f.evidence_message_ids))] for f in d["findings"]])
    prow = []
    for p in d["profiles"]:
        for g, items in p["groups"].items():
            for it in items:
                prow.append([p["conversation_id"], p["platform"], p["account_identifier"], g, it["type"], it["value"], it["label"], it["review"], it["message_id"], it["source_sha256"][:16]])
    sheet("Profiles", ["Conversation", "Platform", "Account", "Group", "Type", "Value", "Label", "Review", "Source message", "Msg SHA-256 (16)"], prow)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def e(x) -> str:
    return html.escape(str(x))


def to_html(d: dict) -> str:
    c = d["case"]
    rows_ind = "".join(
        f"<tr><td>{e(i.type)}</td><td class=mono>{e(i.value)}</td><td>{e(i.label)}</td><td>{e(i.review_status)}</td><td>#{i.message_id}</td><td class=q>{e(i.quote)}</td></tr>" for i in d["indicators"])
    rows_link = "".join(f"<tr><td>{e(l.strength)}</td><td>{l.score:.2f}</td><td>{e(l.reason)}</td><td>{e(l.decision)}</td></tr>" for l in d["links"]) or "<tr><td colspan=4>No matches.</td></tr>"
    rows_msg = "".join(
        f"<tr><td>#{m.id}</td><td>{aware(m.sent_at).strftime('%Y-%m-%d %H:%M:%S')}</td><td>{'Suspect' if m.direction == 'in' else 'Agent/Investigator'}</td><td>{e(m.text)}</td><td class=mono>{m.sha256[:12]}…</td></tr>" for m in d["messages"])
    rows_find = "".join(f"<tr><td>{e(f.type)}</td><td>{e(f.severity)}</td><td>{e(f.text)}</td><td>{','.join('#' + str(i) for i in f.evidence_message_ids)}</td></tr>" for f in d["findings"])
    unverified = [i for i in d["indicators"] if i.review_status != "Accepted" or i.label != "observed"]
    rows_unv = "".join(f"<li>{e(i.type)}: <span class=mono>{e(i.value)}</span> ({e(i.label)}, {e(i.review_status)})</li>" for i in unverified) or "<li>None.</li>"
    def _prof(p: dict) -> str:
        rows = "".join(f"<tr><td>{e(g)}</td><td>{e(it['type'])}</td><td class=mono>{e(it['value'])}</td><td>{e(it['label'])}</td><td>#{it['message_id']}</td></tr>"
                       for g, items in p["groups"].items() for it in items) or "<tr><td colspan=5>No identifiers yet.</td></tr>"
        assoc = "".join(f"<li>{e(a['strength'])} match via {e(a['shared_type'])} {e(a['shared_value'])} with conversation {a['conversation_id']} ({e(a['platform'])}, {e(a['case'] or '-')}) - {e(a['decision'])}</li>"
                        for a in p["associated_accounts"]) or "<li>None.</li>"
        unres = "".join(f"<li>{e(x)}</li>" for x in p["unresolved"]) or "<li>None.</li>"
        return (f"<h3>{e(p['platform'])} / {e(p['display_name'] or p['account_identifier'])} (conversation {p['conversation_id']})</h3>"
                f"<p>Suggested pattern (AI): <b>{e(p['fraud_type'] or 'n/a')}</b> | Verification: {e(p['verification'])}</p>"
                f"<table><tr><th>Group</th><th>Type</th><th>Value</th><th>Label</th><th>Source</th></tr>{rows}</table>"
                f"<p><b>Possible connections</b> (leads only)</p><ul>{assoc}</ul><p><b>Contradictions and unresolved questions</b></p><ul>{unres}</ul>")
    profiles_html = "".join(_prof(p) for p in d["profiles"]) or "<p>No conversations yet.</p>"
    accts = "".join(f"<li>{e(d['accounts'][cv.platform_account_id].platform)} / {e(cv.display_name or cv.external_id)} ({e(cv.state)})</li>" for cv in d["conversations"])
    follow = []
    if any(i.type == "upi" for i in d["indicators"]):
        follow.append("Request account-holder details and a freeze/hold for the UPI IDs listed, through the bank's nodal officer.")
    if any(i.type == "phone" for i in d["indicators"]):
        follow.append("Request subscriber details for the phone numbers listed from the telecom provider.")
    if any(i.type in {"url", "domain"} for i in d["indicators"]):
        follow.append("Preserve and report the websites listed to the host/registrar; capture WHOIS.")
    follow.append("Verify every Pending item manually before relying on it.")
    return f"""<!doctype html><html><head><meta charset=utf-8><title>{e(c.reference)}</title><style>
body{{font-family:Inter,Arial,sans-serif;color:#111;margin:32px;font-size:12px}} h1{{color:#0b2545;font-size:20px;margin:0}} h2{{color:#0b2545;border-bottom:2px solid #0b2545;padding-bottom:3px;margin-top:22px;font-size:14px}}
table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #bbb;padding:4px 6px;text-align:left;vertical-align:top}} th{{background:#0b2545;color:#fff}} .mono{{font-family:Menlo,monospace}} .q{{color:#555;font-style:italic}}
.banner{{background:#0b2545;color:#fff;padding:10px 14px;display:flex;justify-content:space-between}} .warn{{border:1px solid #b45309;background:#fffbeb;padding:8px;margin:12px 0}} .foot{{margin-top:24px;font-size:10px;color:#555;border-top:1px solid #aaa;padding-top:6px}}
</style></head><body>
<div class=banner><div><b>SIDAZ Sentinel – Investigation Report</b><br>Case {e(c.reference)}</div><div>CONFIDENTIAL – FOR OFFICIAL USE<br>{e(d['generated'])}</div></div>
<div class=warn><b>Every item below is an investigative lead for human verification. It is not proof of identity or guilt.</b> AI suggestions are labelled; observed identifiers link to their source messages.</div>
<h2>1. Case details</h2><table><tr><th>Complaint ref</th><td>{e(c.complaint_ref)}</td><th>NCRP ref</th><td>{e(c.ncrp_ref)}</td></tr><tr><th>Category</th><td>{e(c.category)}</td><th>District</th><td>{e(c.district)}</td></tr>
<tr><th>Subject handle</th><td>{e(c.subject_handle)}</td><th>Subject phone</th><td>{e(c.subject_phone)}</td></tr><tr><th>Website URL</th><td colspan=3>{e(c.subject_url)}</td></tr><tr><th>Background</th><td colspan=3>{e(c.background)}</td></tr></table>
<h2>2. Accounts engaged</h2><ul>{accts}</ul>
<h2>3. Suggested fraud pattern (AI suggestion)</h2><p><b>{e(d['pattern'])}</b> – supporting messages: {', '.join('#' + str(i) for i in d['pattern_evidence'][:15]) or 'none'}</p>
<h2>4. Identifiers and claims</h2><table><tr><th>Type</th><th>Value</th><th>Label</th><th>Review</th><th>Source</th><th>Quoted text</th></tr>{rows_ind}</table>
<h2>4a. Suspect account profiles (evidence-linked, not identification)</h2>{profiles_html}
<h2>5. Cross-conversation matches</h2><table><tr><th>Strength</th><th>Score</th><th>Reason</th><th>Investigator decision</th></tr>{rows_link}</table>
<h2>6. Findings, alerts and Policy Guard actions</h2><table><tr><th>Type</th><th>Severity</th><th>Text</th><th>Evidence</th></tr>{rows_find}</table>
<h2>7. Message timeline (originals, with SHA-256)</h2><table><tr><th>ID</th><th>Time (UTC)</th><th>From</th><th>Text</th><th>SHA-256</th></tr>{rows_msg}</table>
<h2>8. Unverified items</h2><ul>{rows_unv}</ul>
<h2>9. Recommended follow-up</h2><ul>{''.join(f'<li>{e(x)}</li>' for x in follow)}</ul>
<h2>10. Integrity</h2><p>Audit chain intact: <b>{e(d['audit'].get('ok'))}</b> ({d['audit'].get('checked')} entries). Chain head: <span class=mono>{e(d['audit'].get('head', 'n/a'))}</span><br>This file's SHA-256 is recorded in the export register and shown at download.</p>
<h2>Annex: certificate under Section 63, Bharatiya Sakshya Adhiniyam, 2023 (DRAFT template)</h2>
<p>This annex is a helper to prepare the certificate. It does not by itself make evidence admissible. Part A (person in charge of the system) and Part B (expert) must be completed and signed by the responsible persons.</p>
<table><tr><th>Computer resource</th><td>SIDAZ Sentinel server, version 0.1, case {e(c.reference)}</td></tr><tr><th>Hash algorithm</th><td>SHA-256</td></tr><tr><th>Records exported</th><td>{len(d['messages'])} messages, {len(d['indicators'])} indicators</td></tr><tr><th>Part A signature / name / designation / date</th><td>&nbsp;</td></tr><tr><th>Part B signature / name / designation / date</th><td>&nbsp;</td></tr></table>
<div class=foot>CONFIDENTIAL – FOR OFFICIAL USE · {IST_NOTE} · Generated by SIDAZ Sentinel (prototype)</div></body></html>"""


async def to_pdf(html_text: str) -> bytes:
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page()
        await pg.set_content(html_text)
        pdf = await pg.pdf(format="A4", print_background=True, margin={"top": "14mm", "bottom": "14mm", "left": "10mm", "right": "10mm"})
        await b.close()
    return pdf


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def action_packs(d: dict) -> dict:
    """Editable DRAFTS for the officer. Nothing is sent by the system. Legal references must be reviewed before use."""
    c = d["case"]
    acc = [i for i in d["indicators"] if i.review_status == "Accepted" and i.label == "observed"]
    pend = [i for i in d["indicators"] if i.review_status == "Pending" and i.label == "observed"]
    use = acc or pend
    note = "" if acc else "NOTE: no indicator is Accepted yet; this draft lists Pending observed items. Verify before sending.\n\n"

    def lst(types):
        return "\n".join(f"  - {i.type.upper()}: {i.value}  (source message #{i.message_id})" for i in use if i.type in types) or "  - (none)"
    bank = f"""{note}To: The Nodal Officer, [Bank / Payment Service Provider]
From: [Investigating Officer, Unit]
Date: [date]
Subject: Request to place hold/freeze and furnish account details – Ref {c.reference} / NCRP {c.ncrp_ref or '[ref]'}

Sir/Madam,
In connection with the above complaint, the following payment identifiers were obtained in the course of an authorised investigation. Kindly (1) place a lien/hold on any credit received, (2) furnish KYC, account-opening and transaction details, and (3) confirm action taken.

{lst({'upi', 'bank_account', 'ifsc', 'wallet'})}

Legal basis: [cite the applicable BNSS/IT Act provisions after legal review].
Please treat this request as urgent.

[Name, rank, unit, contact]"""
    telecom = f"""{note}To: The Nodal Officer, [Telecom Service Provider]
Subject: Request for subscriber details / CDR – Ref {c.reference}

Kindly furnish subscriber (CAF) details and call detail records for the period [from] to [to] for:

{lst({'phone'})}

Legal basis: [cite after legal review].
[Name, rank, unit, contact]"""
    platform = f"""{note}To: [Platform] Law Enforcement Response Team
Subject: Preservation and takedown request – Ref {c.reference}

Please preserve account data and consider action on the following identifiers linked to fraud under investigation:

{lst({'handle', 'url', 'domain', 'email'})}

[Name, rank, unit, contact]"""
    return {"bank_freeze": bank, "telecom_request": telecom, "platform_takedown": platform,
            "disclaimer": "Drafts for officer review. The system never sends these. Legal references must be added and verified by a qualified officer."}
