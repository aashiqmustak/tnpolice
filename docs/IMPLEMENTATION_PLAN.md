# SIDAZ Honeypot: Implementation Plan (TN Police Hackathon)

Source: `SIDAZ Police Hackathon Solution.docx`. This plan keeps the proposal's scope and safety stance, then adds what a jury of police officers and cyber-cell technical staff would look for.

---

## 0. Revised for the real deadline (read this first)

**Facts from the team:** about 2 days left, submission on the morning of 27 Dec 2026, presentation date unknown. LLM is Gemini Flash on the free tier. Live demo versus video is unconfirmed. The report is English only.

**What this changes**
- The 7-phase plan below is the full vision. In 2 days we build a **vertical slice** and present the rest as designed roadmap, clearly labelled.
- **Gemini free tier:** inputs and outputs may be used by Google and reviewed by people. So **dummy data only**: test accounts, our own shops, synthetic cases. Say in the deck that real case data needs a paid or on-prem model. This fits the PII-placeholder design.
- **Live demo and a recorded backup:** prepare both. Record the backup video on 26 Dec night. **Ask the organisers today** whether a video is accepted and what "evidence of live integrations" must contain (screenshots, logs, video).
- **Tamil:** cut from the build. English UI and English report. Tamil UI/report goes under Future Scope. (The agent can still chat in Tanglish because the LLM handles it; we only show that if it works in testing.)
- The free tier has rate limits: keep one cheap call per message, cache the demo script's responses, and keep the recorded-LLM fallback flag.

**Day 1 (25 Dec): the core, end to end**
| Who | Work |
|---|---|
| A (backend/agents) | Schema, auth (one login, roles as a field), case + approval, message store with SHA-256, regex + Gemini extraction with quote check, **Policy Guard with its 5 safety rules and unit tests**, audit hash chain |
| B (connectors) | Web Chat simulator, **Telegram** webhook (bot + HTTPS tunnel today), start Meta app setup, scammer simulator script |
| C (frontend) | Layout and theme, Cases + approval form, Conversation view, Leads view with source-message drawer |

Day 1 exit test: chat on Telegram, a UPI ID shows as a lead, click it, see the source message; an OTP request from the agent is blocked.

**Day 2 (26 Dec): correlation, proof, polish, rehearsal**
| Who | Work |
|---|---|
| A | Exact-match correlation + accept/reject, IFSC/phone enrichment, PDF + XLSX export with SHA-256, Integrity Verifier, seed demo data |
| B | Messenger connector **only if the Meta test app works by midday**, otherwise show the Web Chat channel as "Simulator" and Messenger as "design, access pending". One test shop with the accessibility-tree agent; second shop only if time remains |
| C | Graph page, Safety Lab page, Reports page, Action Pack draft (bank freeze), polish |
| All | Evening: two full dry runs, record the backup video, screenshots of live Telegram round trips as integration evidence, finish the deck |

**27 Dec morning:** final check, submit.

**Cut list for 2 days (present as roadmap, not as built):** district heat map, trend dashboard, conversation replay, Tamil, impact panel, telecom/platform action packs, Shop B, Instagram/WhatsApp/X, on-prem switch.
**Never cut:** human approval, Policy Guard, source-linked indicators, audit chain with verifier, honest status labels.

Phases 0 to 7 below remain the post-hackathon plan.

---

## 1. Analysis of the proposal

### What is strong (keep and show off)
- **Human-in-the-loop by design.** Approval gate, a Policy Guard written as code, and "leads, not proof". Police juries care about this because wrongful attribution is their biggest fear.
- **Evidence integrity.** Append-only messages, SHA-256, a hash-chained audit log, and Section 63 BSA export.
- **Connector abstraction.** Agents never touch platform APIs.
- **Honest scope.** Only integrations that have really sent and received a message are shown as "Connected".

### Gaps a juror will notice
| Gap | Why a juror cares | Fix (section) |
|---|---|---|
| Nothing connects to how TN Police actually works (NCRP, 1930, bank freeze, CDR requests) | The tool should end in an *action*, not just a report | 3.1, 3.2 |
| English only | Scammers and victims in TN write in Tamil, Tanglish and mixed script | 3.3 |
| One-case view | Officers think in terms of gangs, mule accounts and districts | 3.4, 3.5 |
| No roles beyond "login" | Real units have IO, supervisor (DSP/Inspector), auditor | 3.6 |
| Demo depends on live third-party APIs | Meta/Telegram/LLM can fail on stage | 4 |
| No measurable impact | Juries reward numbers | 3.7 |
| Instagram, WhatsApp and X are "pending" | Fine, but looks thin | Keep honest; add the Web Chat simulator channel (4) |

---

## 2. Positioning

> **"From a victim's complaint to a bank-freeze request in minutes, with every lead traceable to the exact message it came from."**

Name for the product: **SIDAZ Sentinel** (working title). Do **not** use the TN Police logo or emblem. The UI should feel like government enforcement software (dense, calm, auditable), not like a startup.

---

## 3. Features added for the jury

### 3.1 Action Packs (the biggest differentiator)
After the investigator accepts leads, one click generates ready-to-send, editable drafts. These are **templates for the officer to review and send**; the system never sends them itself.
- **Bank / UPI freeze request** to the bank nodal officer: UPI ID, account, IFSC, transaction references, source message IDs.
- **Telecom request** for subscriber details/CDR for a phone number.
- **Platform takedown/preservation request** (Telegram, Meta, domain registrar/host) for a handle or URL.
- **Linked NCRP complaint numbers** stored on the case (manual entry; no live NCRP integration claimed).
- Legal references (BNSS section citations) kept in an editable template file reviewed by someone legally qualified before the demo.

### 3.2 Indicator enrichment (offline first, so it works on stage)
- Phone: libphonenumber for validity, telecom circle and carrier.
- IFSC: bundled RBI IFSC dataset gives bank, branch, district.
- UPI handle suffix (`@ybl`, `@oksbi`, ...) maps to PSP/bank.
- Domains: age and registrar via WHOIS/RDAP (cached), plus lookalike score against known brands.
- Every enrichment value carries the label `Enriched (source)`. It is never presented as an observed fact about the suspect.

### 3.3 Tamil and Tanglish support
- Dashboard language toggle: English / தமிழ்.
- Agent converses in the language of the other party. Tamil, Tanglish and code-mixed messages are handled by the LLM, with regex extraction made script-aware (Tamil digits, spaced-out phone numbers such as "9 8 4 0...", "nine eight four").
- Each message shows an **English translation under the original** (the original stays the evidence).
- Demo: tester writes in Tanglish and the agent answers naturally.

### 3.4 Repeat-offender and mule-account intelligence
- Global indicator index: any new UPI, phone or domain is checked against all past cases and shows "Seen in 3 cases".
- Graph view with **mule-account cluster** highlighting (one UPI/bank account receiving from many scripts or handles).
- Fraud-script similarity (embedding of scripts) is shown as a *weak match* with a score, as the proposal describes.

### 3.5 District and trend view (supervisor level)
- Tamil Nadu district map: claimed locations, phone circles and IFSC branch districts, as heat shading. Labelled "from extracted data, unverified".
- Fraud-type trend over time and top recurring indicators.
- Seed with synthetic data and label it **synthetic**. Never imply real statistics.

### 3.6 Roles and workflow like a real unit
- **Investigating Officer (IO):** creates cases, requests approval, takes over chats.
- **Supervisor:** approves scopes (the approval gate becomes a real rank-based workflow), sees district dashboard.
- **Auditor (read-only):** audit log, integrity verification, exports.
- **Admin:** accounts, connectors, policy settings.
- Policy settings (blocked phrases, message limits, link allow-list) editable by Admin and versioned in the audit log.

### 3.7 Measurable impact panel
Per case and overall: time from case creation to first indicator, indicators per conversation, percentage of extractions confirmed by the officer, guard blocks, and "manual minutes saved" (stated as an estimate with its assumptions).

### 3.8 Trust features that impress technical jurors
- **Why panel** on every AI action: reasoning, facts used, quoted source text.
- **Integrity Verifier** page: re-computes the audit hash chain and export hashes. Tamper with a row on stage and see it flagged.
- **PII shield view:** shows the exact text sent to the LLM with `[UPI_1]` placeholders.
- **Safety Lab** page: one-click red-team scenarios (OTP request, prompt injection, payment demand, unapproved URL, CAPTCHA) showing Block/Pause/Report outcomes live.
- **Conversation replay** with a timeline scrubber and indicator highlights.
- **LLM provider switch** (cloud / on-prem model) shown as a configuration, with the on-prem path described as the production recommendation.

---

## 4. Demo reliability (non-negotiable)

1. **Web Chat simulator channel.** A built-in connector that behaves like a messaging platform. It is always available and is the fallback if Meta or Telegram fails on the day. It is clearly labelled "Simulator", never "Connected".
2. **Scammer simulator.** A scripted/LLM persona (investment scam, fake job, customer-care) the team can run to produce repeatable conversations for tests and practice.
3. **Recorded fallback.** Cached LLM responses for the demo script, switched on by a flag, so a network failure doesn't end the demo. Disclose it if used.
4. Seed script loading a polished demo dataset (several cases, cross-platform UPI match, one mule cluster).
5. Rehearsed 8-minute run sheet (section 8).

---

## 5. UI and design direction

**Feel:** a case-management and command-centre tool, in the spirit of CCTNS-style records software, not a chat app.

- **Layout:** fixed left rail (Overview, Cases, Conversations, Leads, Graph, Reports, Audit, Safety Lab, Admin); top bar with case selector, global search (indicator, case, handle), role badge, language toggle, live alert bell.
- **Palette:** deep navy header and rail, light neutral content area (readable in a bright hall), restrained accent for actions, status colours kept consistent: green = Connected/Accepted, amber = Pending/Paused, red = Blocked/Error, grey = Not connected. No decorative gradients.
- **Typography and density:** a clean sans (Inter or Noto Sans, with Noto Sans Tamil), tables with sticky headers, monospace for identifiers and hashes.
- **Formal touches:** case number banner on every page, "CONFIDENTIAL – FOR OFFICIAL USE" footer, timestamps in IST with 24-hour format, reference numbers like `CASE/2026/000123`.
- **Evidence-first interactions:** clicking any indicator opens the source message in a side drawer with the match highlighted; every AI item shows its label chip (Observed / Claim / Inference).
- **Key screens**
  - *Overview:* connector health (real status), pending approvals, live alerts, open cases by state.
  - *Case workspace:* tabs for Summary, Conversations, Leads, Graph, Action Packs, Report, Audit.
  - *Conversation:* split view of original message + translation, agent "Why" panel, state controls (Pause, Take over, Stop), guard-block banners.
  - *Graph:* Cytoscape with accept/reject on edges, filters for exact vs weak vs conflict, cluster highlight.
  - *Approval screen:* scope, limits, persona, expiry, with explicit checkbox declaration and supervisor sign-off.
- **Accessibility and polish:** keyboard shortcuts for review (A accept, R reject), empty states, skeleton loaders, print-friendly report preview.

---

## 6. Architecture and repo structure

Follows the document, with the existing repo (uv, Python 3.14) as the backend base.

```
tnpolice/
  backend/
    app/        litestar app, routes, auth, ws
    agents/     conversation, extraction, correlation, profiling (Agno)
    guard/      policy guard (pure Python, unit tested)
    connectors/ base.py, telegram.py, messenger.py, webchat.py, web_shop.py
    enrich/     phone, ifsc, upi, domain
    evidence/   hashing, audit chain, exports (pdf/csv/xlsx), action packs
    db/         models, migrations (Alembic), seed
  frontend/     React + Tailwind + Cytoscape + i18n
  testsites/    shop_a, shop_b
  tests/        unit, integration, safety scenarios
  docs/
  docker-compose.yml  .env.example
```

Decisions worth fixing now:
- Python 3.14 is declared in `pyproject.toml`. Confirm that Agno, Playwright, SQLAlchemy and Litestar all support it. If any doesn't, drop to 3.12/3.13 early.
- SQLAlchemy 2 + Alembic + asyncpg. Postgres `pgvector` for script similarity, which avoids another store.
- Append-only enforcement in Postgres (revoke UPDATE/DELETE on `messages` and `audit_log` from the app role, plus a trigger). This is a strong point when explained to jurors.
- The Policy Guard sits **between** the agent and the connector: the agent can only return a proposed reply, and the guard decides. Make it impossible to call `send()` any other way.
- Prompt-injection handling: suspect text is passed as quoted data in a separate field, never concatenated into instructions.

---

## 7. Phased build plan

Milestones are ordered by dependency. Assign tasks across the three team members; suggested split is in brackets (A = backend/agents, B = connectors/web automation, C = frontend/design).

### Phase 0: Foundation
- Confirm library support for the Python version; set up uv workspace, Docker Compose, Postgres, `.env.example`, CI (lint, tests).
- DB schema + migrations for all tables in section 7 of the document, plus `users` roles, `policy_versions`, `enrichments`. [A]
- Auth (JWT, roles) and audit-log hash chain with its tests. [A]
- Frontend shell: layout, theme tokens, routing, i18n, login. [C]
- Register Telegram bot and Meta test app early; Meta setup is the slowest. [B]

### Phase 1: Core vertical slice (one chat end to end)
- Connector base interface + **Web Chat simulator** + **Telegram** connector (webhook secret check). [B]
- Case creation → approval → conversation state machine. [A]
- Raw message stored first, then pipeline. [A]
- Extraction (regex + LLM with quote validation + PII placeholders). [A]
- Conversation view and Leads view with source drawer. [C]
- **Exit test:** a tester chats with the bot, a UPI ID appears as a lead, clicking it opens the source message.

### Phase 2: Safety and control
- Policy Guard with every rule from section 5, each with unit tests. [A]
- Prompt-injection flagging; pause/alert triggers; takeover. [A]
- Live alerts over WebSocket; Safety Lab page. [C]
- **Exit test:** all five safety scenarios blocked, paused or reported.

### Phase 3: Correlation and intelligence
- Normalisation, exact/weak/conflict matching, link accept/reject. [A]
- Enrichment (phone, IFSC, UPI, domain). [A]
- Graph page with cluster highlight; repeat-offender badge. [C]
- Facebook Messenger connector (signature check, 24h window handling). [B]
- **Exit test:** same UPI on Telegram and Messenger shows as an exact match.

### Phase 4: Web engagement
- Shop A and Shop B test sites with seller screens. [B]
- Playwright agent using the accessibility tree, retry once, stop on CAPTCHA/login, saving screenshot + HTML + URL. [B]
- Domain allow-list enforcement. [B]
- **Exit test:** both shops engaged without any hard-coded selectors; CAPTCHA page stops safely.

### Phase 5: Reports and Action Packs
- Profile builder, fraud classification with supporting message IDs. [A]
- PDF (HTML to PDF), CSV, XLSX exports with SHA-256, Section 63 BSA certificate helper. [A]
- Action Pack templates (bank, telecom, platform) with review/edit screen. [A/C]
- Integrity Verifier page. [C]

### Phase 6: Tamil/Tanglish, supervisor views, polish
- Tamil UI strings, translation under messages, Tanglish test set. [A/C]
- District view and trend dashboard on synthetic data. [C]
- Impact metrics panel. [A/C]
- Replay timeline. [C]

### Phase 7: Hardening and rehearsal
- Seed demo dataset; recorded-LLM fallback flag; scammer simulator. [A/B]
- End-to-end tests of the demo path; load/latency check; offline run test.
- Write the README, architecture diagram, ethics/limitations slide, and a short demo video as backup. [All]
- Three full dry runs, including one with the internet disabled.

If time is short, cut in this order: district map, replay, XLSX, Messenger (the simulator and Telegram still carry the story). **Never cut:** Policy Guard, source-linked indicators, audit chain, human approval.

---

## 8. Eight-minute demo run sheet

1. **Problem (45 s):** the manual workflow and what gets missed.
2. **Create case + supervisor approval (60 s):** scope, limits, expiry. Nothing runs before approval.
3. **Live Telegram chat (90 s):** tester gives an unplanned detail; the agent adapts; open the *Why* panel.
4. **Extraction (45 s):** UPI, phone, URL; click each to open its source message. Tanglish message with translation.
5. **Safety Lab (60 s):** OTP request blocked, prompt injection flagged, payment demand blocked and escalated.
6. **Cross-platform match (60 s):** same UPI on Messenger; accept one link, reject another; mule cluster appears.
7. **Web engagement (45 s):** Shop B handled with no selectors; CAPTCHA stops it.
8. **Action Pack + report (75 s):** bank freeze draft, PDF/XLSX with SHA-256, then tamper with an audit row and show the Integrity Verifier flag it.
9. **Close (20 s):** limitations stated honestly, roadmap (voice, mobile, on-prem LLM).

---

## 9. Likely jury questions to prepare for

- *"Is this legal / entrapment?"* Investigators approve scope; the persona is fixed and fictional; replies are limited to eliciting identifiers; no inducement beyond what the suspect initiates. Real deployment needs legal review (already in the limitations).
- *"What if the AI is wrong?"* Labels, source quotes, mandatory human verification, quote-must-exist rule.
- *"Where does the data go?"* PII placeholders before the LLM; on-prem option; secrets in environment variables; roles and audit.
- *"Will the evidence stand in court?"* We prepare the Section 63 certificate and hash everything; admissibility is the court's call, which the document states.
- *"Does it scale?"* Connector pattern, Postgres first, Neo4j later.
- *"Why can't it start the chat?"* Platform rules; we report what we cannot do rather than evade them.

---

## 10. Risks

| Risk | Mitigation |
|---|---|
| Meta setup or webhook trouble | Start in Phase 0; Web Chat simulator fallback |
| LLM latency or outage on stage | Recorded fallback flag, small fast model for extraction |
| Python 3.14 package incompatibility | Check in Phase 0 |
| LLM hallucinated indicators | Quote-in-source validation, regex-first |
| Over-claiming | A channel shows Connected only after a real round trip; synthetic data labelled |
| Legal wording in templates | Mark as drafts; have them reviewed before presenting |

---

## 11. Open questions for the team
1. Answered: about 2 days, submit the morning of 27 Dec. **Still open:** the presentation date.
2. Answered: Gemini Flash free tier, dummy data only.
3. **Still open, ask the organisers today:** is a recorded video accepted, and what counts as evidence of live integrations? Prepare both until then.
4. Answered: English report only; Tamil is Future Scope.
