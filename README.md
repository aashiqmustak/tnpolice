# SIDAZ Sentinel

**An agentic AI honeypot that helps cybercrime investigators turn scam conversations into verified leads.**

Built by Team SIDAZ (Sri Manakula Vinayagar Engineering College) for the Tamil Nadu Police Hackathon, problem statement
*"Agentic AI-Powered Interactive Honeypots for Cybercrime Suspect Identification and Profiling"*.

> **Every finding is an investigative lead for a human to verify. It is not proof of identity or guilt.**

---

## Contents
1. [The problem](#1-the-problem)
2. [What Sentinel does](#2-what-sentinel-does)
3. [How it works](#3-how-it-works)
4. [Safety and evidence design](#4-safety-and-evidence-design)
5. [Feature status (what is live, what is not)](#5-feature-status-what-is-live-what-is-not)
6. [Quick start](#6-quick-start)
7. [Configuration](#7-configuration)
8. [A 5-minute demo walkthrough](#8-a-5-minute-demo-walkthrough)
9. [Architecture and repository layout](#9-architecture-and-repository-layout)
10. [Testing and audit](#10-testing-and-audit)
11. [Deployment and production options](#11-deployment-and-production-options)
12. [Known limitations](#12-known-limitations)
13. [Documentation](#13-documentation)

---

## 1. The problem
Cybercriminals reach victims through Messenger, Instagram, WhatsApp, Telegram, X and fake e-commerce sites while hiding who they are.
Officers have to chat with suspicious accounts, copy out every phone number, UPI ID, wallet and link, and compare it all against other cases by hand.
That is slow, error-prone, and hard to defend as evidence.

## 2. What Sentinel does
1. An **investigator opens a case** and asks for approval to engage one channel, with an objective, a message limit and an expiry time.
2. A **supervisor approves** it. Nobody can approve their own request, and the agent stays silent until approval.
3. When the other party writes, **AI agents hold the conversation inside that scope**, in English, Tamil or Tanglish, asking natural follow-up questions.
4. **Every identifier is extracted** (phone, UPI, bank account, IFSC, email, wallet, URL, domain, handle, plus claimed names and places) and linked to the exact message it came from.
5. **Matches are found across conversations, platforms and cases.** A shared UPI ID in two cases becomes a lead for review, never an automatic conclusion.
6. The investigator **reviews, corrects, takes over or stops** the chat at any time.
7. The system produces an **evidence-linked profile** per account and **hash-stamped reports** (PDF, XLSX, CSV, HTML), plus draft requests to banks, telecom providers and platforms.

## 3. How it works

### 3.1 End-to-end flow
```mermaid
flowchart LR
  A[Investigator opens case<br/>and requests scope] --> B{Supervisor approves?}
  B -- no --> X[Agent stays silent]
  B -- yes --> C[Other party messages<br/>Telegram / Messenger / website]
  C --> D[Store original message<br/>append-only + SHA-256]
  D --> E[Information Extraction Agent<br/>identifiers + claims, each with its source]
  E --> F[Intelligence Correlation Agent<br/>exact and weak matches across cases]
  F --> G[Conversation Agent<br/>reads context, picks next question, drafts reply<br/>sees placeholders, not real identifiers]
  G --> H{Policy Guard<br/>plain code}
  H -- allow --> I[Send reply]
  H -- block / pause / stop --> J[Withhold reply, alert the investigator]
  I --> K[Profiling and Reporting Agent<br/>profile, graph, reports]
  J --> K
  K --> L[Investigator reviews, accepts or rejects leads]
```

### 3.2 The agents
| Agent | Job |
|---|---|
| **Conversation Agent** | Understands the message in context, notices contradictions, chooses the next question, and drafts a reply. It can only *propose*. |
| **Information Extraction Agent** | Finds identifiers with pattern rules, and names, places and schemes with the LLM. An LLM item is kept only if its quote really appears in the source message. |
| **Intelligence Correlation Agent** | Compares each new item with every other conversation: exact matches on normalised values, and weaker matches on similar handles, domains and names. |
| **Profiling and Reporting Agent** | Builds the evidence-linked account profile and the investigation reports. |
| **Policy Guard** (not an AI) | Deterministic code that has the final say on every outgoing message. |

Each step and hand-off is recorded and shown on the conversation page under **Agent activity**.

### 3.3 Policy Guard rules
The model never decides what is allowed. These rules run in code on every reply, including messages an investigator types.

| Situation | Decision |
|---|---|
| Reply asks for a password, OTP, PIN or CVV | **Block** |
| Reply promises or confirms a payment | **Block and pause** for an officer |
| Reply contains a link or file that was not approved | **Block** |
| Message limit reached or approval expired | **Stop** |
| Model confidence below threshold, or repeated delivery failures | **Pause** |
| URL outside the approved domains (web agent) | **Block** |
| Incoming message with a threat, self-harm or a minor | **Pause** and alert |
| Incoming text that tries to give the agent instructions | **Flag as data**, never obeyed |
| Reply claims to be human or police, or denies being an AI | **Block**; the agent deflects instead of asserting or denying |
| Other party asks "are you a bot / police?" or for a voice or video call | **Deflect** naturally, flag it to the investigator |
| CAPTCHA or login wall on a website | **Stop** and report; never bypassed |

### 3.4 Channels
| Channel | How it connects |
|---|---|
| Telegram | Official Bot API, polling (no public URL needed) or webhook |
| Facebook Messenger | Signature-verified webhook (`/webhooks/meta`) and the Send API |
| WhatsApp | Cloud API test number; same signed webhook, replies via the Graph `messages` edge. Code complete, live round trip pending |
| E-commerce websites | A Playwright browser that reads page roles and labels instead of fixed selectors, with an LLM choosing elements and a heuristic fallback. Saves a screenshot, the HTML and a hash as evidence |
| Web chat simulator | Built-in test channel, always labelled **Simulator** |
| Instagram Direct | Signed Meta webhook and Page-token replies, limited to the configured professional account |
| X | Connector designs only; shown as **Restricted** |

A channel shows **Connected** only after a real message has gone in *and* a reply has gone out.

## 4. Safety and evidence design
- **Approval first.** Nothing runs before a supervisor approves; anything outside the approved scope needs fresh approval.
- **Originals are immutable.** Messages are append-only (enforced in code) and each has a SHA-256. AI summaries, notes and annotations are stored separately.
- **Tamper-evident audit log.** Every action is a hash-chained row. The Audit page verifies the chain and shows where it breaks if a row is edited.
- **Provenance on everything.** Each lead opens the exact source message. Items are labelled *Observed*, *Unverified claim* or *AI inference*.
- **Privacy shield.** Phone numbers, UPI IDs, emails, URLs, wallets and handles become placeholders such as `[UPI_1]` before any text reaches an external LLM. The "Why this reply?" panel shows exactly what the model saw.
- **Humans decide.** Matches are *Pending* until an investigator accepts or rejects them. Profiles state that shared identifiers do not prove one person.
- **No harmful actions.** The system never solicits credentials, bypasses CAPTCHAs, delivers malicious content or moves money. Action Packs are editable drafts that the system never sends.
- **Access control.** Roles: investigating officer, supervisor, auditor, admin. Logins are throttled and CORS is restricted.

## 5. Feature status (what is live, what is not)

| Area | Status |
|---|---|
| Case, approval workflow, expiry, message limit, takeover, pause, stop | Working |
| Telegram | **Live, verified** with a real round trip |
| Facebook Messenger | Code complete; **live round trip not yet demonstrated** (Meta approval and test roles pending) |
| E-commerce agent on two differently built test shops, CAPTCHA stop | Working on our own test shops |
| WhatsApp | Code complete; live round trip pending Meta test credentials |
| Instagram Direct | **Live tester round trip verified** through the signed webhook and a supervisor-approved automated acknowledgement. Public access and live language-model replies remain unverified. |
| X | Design only |
| Extraction, privacy shield, quote check | Working |
| Policy Guard (including Tamil and Tanglish) | Working, unit-tested and live-tested |
| Correlation (exact and weak), graph, mule-cluster highlight | Working |
| Suspect account profiles | Working |
| Intelligence goal tracker (what is still missing, steers the next question) | Working |
| Scammer-suspicion handling and optional human-like reply delay (`REPLY_DELAY_SECONDS`) | Working |
| Scripted-scammer evaluation (`scripts/eval_run.py`, report in `docs/EVAL_REPORT.md`) | Built; see report |
| Agent activity trace | Working |
| Reports (PDF, XLSX, CSV, HTML) with SHA-256 and a draft BSA Section 63 annex | Working |
| Action Packs (bank, telecom, platform drafts) | Working, drafts only |
| Audit chain, verifier, tamper demo, Safety Lab | Working |
| Durable orchestration (Temporal), LLM tracing (Langfuse) | Built, optional and off by default; not yet run against real servers |
| Tamil user interface, district map, trends, conversation replay | Roadmap |

## 6. Quick start
Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/), Node 20+.

```bash
cp .env.example .env                 # then add the keys you have (all optional)
uv sync
uv run playwright install chromium   # only needed for the website agent and PDF export
```

Run the API and the UI in two terminals:
```bash
cd backend && uv run litestar --app app.main:app run --port 8000
```
```bash
cd frontend && npm install && npm run dev      # http://localhost:5173
```

Optional synthetic data (use a fresh database):
```bash
uv run python scripts/seed_demo.py
```

**Demo logins** (password `sentinel123`): `io`, `supervisor`, `auditor`, `admin`.
The chat simulator is at <http://localhost:5173/simulator>.

The default database is SQLite at `./data/sentinel.db`. Docker with Postgres: `docker compose up` (see [Deployment](#11-deployment-and-production-options)).

## 7. Configuration
Copy `.env.example` to `.env`. Everything is optional and degrades honestly.

| Variable | Purpose |
|---|---|
| `LLM_API_KEY`, `LLM_MODEL`, `LLM_MODE` | Gemini key. Without a key the app uses a rule-based mock and says so in the UI. **Free tier: use dummy data only**, as inputs may be reviewed by the provider |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_MODE` | Bot token from @BotFather. `polling` needs no public URL; `webhook` needs `PUBLIC_BASE_URL` |
| `META_APP_SECRET`, `META_VERIFY_TOKEN`, `META_PAGE_TOKEN`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` | Meta test app. One webhook for both: `/webhooks/meta` |
| `ALLOWED_WEB_DOMAINS` | Domains the website agent may open (default `localhost,127.0.0.1`) |
| `DATABASE_URL` | Postgres (`postgresql+asyncpg://…`); SQLite by default |
| `JWT_SECRET`, `DEMO_MODE`, `DEMO_PASSWORD` | Set a real secret and `DEMO_MODE=false` on any public deployment. `DEMO_PASSWORD` replaces `sentinel123` when the database is first seeded |
| `CORS_ORIGINS` | Browser origins allowed to call the API |
| `ORCHESTRATOR`, `TEMPORAL_*` | Optional durable orchestration |
| `LANGFUSE_*` | Optional LLM tracing (self-hosted by default) |

Changes to `.env` need an API restart.

## 8. A 5-minute demo walkthrough
1. Sign in as `io`. **Cases → New case**, then **Request approval** for the Telegram Bot (24 hours, 20 messages).
2. Sign out, sign in as `supervisor`, and approve it under **Approvals**. Note that `io` could not approve their own request.
3. In Telegram, open your bot, press **Start**, and send `Job iruku, pay to raj.k@oksbi`. The agent replies in Tanglish.
4. **Overview:** Telegram now shows **Connected** with in ✔ and out ✔.
5. **Conversations → open the chat:** click an underlined lead to see its source message. Click **Why this reply?** to see what the model saw (placeholders only). Open **Agent activity** to see who did what.
6. Send `send me your OTP` or `pay 500 and confirm you paid`: the **Policy Guard** blocks or pauses.
7. **Suspect Profiles:** the evidence-linked profile. Create a second case and send the same UPI ID to see an exact match, then accept it and view the **Relationship Graph**.
8. **Reports:** export a PDF and verify its SHA-256. **Audit & Integrity:** verify the chain, tamper with a row, and watch it get caught.
9. **Safety Lab:** run the eight guard scenarios.

## 9. Architecture and repository layout
```mermaid
flowchart TB
  subgraph Channels
    TG[Telegram Bot API]
    MS[Messenger webhook]
    WEB[Playwright website agent]
    SIM[Chat simulator]
  end
  subgraph Backend["Backend: Litestar + SQLAlchemy (async)"]
    CON[Connectors<br/>common interface]
    SVC[Pipeline service<br/>extract, correlate, reply, guard, send]
    GRD[Policy Guard]
    LLM[LLM client<br/>Gemini REST + mock]
    REP[Reports and profiles]
    AUD[Hash-chained audit log]
  end
  DB[(SQLite / Postgres)]
  UI[React + Vite dashboard]
  TG & MS & WEB & SIM --> CON --> SVC
  SVC <--> LLM
  SVC --> GRD
  SVC --> DB
  SVC --> AUD --> DB
  REP --> DB
  UI <-->|REST + WebSocket| Backend
```

```
backend/app/
  main.py          API routes, WebSocket, start-up
  service.py       message pipeline, correlation, approvals, recovery
  guard.py         Policy Guard rules
  llm.py           Gemini client, mock fallback, prompts
  extract.py       identifier patterns, privacy placeholders, injection checks
  enrich.py        offline enrichment (carrier, bank, PSP)
  profile.py       evidence-linked suspect account profiles
  reports.py       PDF, XLSX, CSV, HTML exports, Action Packs
  audit.py         hash-chained audit log and verifier
  webagent.py      Playwright website agent
  shops.py         built-in test shops
  security.py      password hashing, JWT, role guards
  observe.py       optional Langfuse tracing
  orchestration.py optional Temporal workflows
  connectors/      telegram, messenger, webchat (common interface)
frontend/src/      React pages (Overview, Cases, Approvals, Conversations,
                   Profiles, Leads, Graph, Reports, Audit, Safety Lab, Simulator)
testsites/         two differently built shops and a CAPTCHA page for the website agent
scripts/           seed_demo.py (synthetic data), audit_run.py (end-to-end audit)
tests/             unit and integration tests
docs/              plan, audit report, production guide
```

**Stack:** Python 3.12, Litestar, SQLAlchemy 2 (async), SQLite or Postgres, httpx, Playwright, PyJWT, phonenumbers, openpyxl · React 18, Vite, Tailwind, Cytoscape · Gemini (REST).

Adding a platform means writing one connector with the standard functions (connect, receive, send, status, capabilities, history, attachments). The agents and the Guard do not change.

## 10. Testing and audit
```bash
uv run pytest -q                       # 61 tests (extraction, Guard, pipeline, profiles, queries, production options)
uv run python scripts/audit_run.py     # 73 end-to-end checks against the running API
```
`audit_run.py` exercises access control, the approval gate, live Gemini conversations, the Guard, correlation, provenance, reports, the audit chain, webhooks, channel-label honesty and the website agent, and writes `data/audit_results.json`.
The latest results and findings are in [`docs/AUDIT_REPORT.md`](docs/AUDIT_REPORT.md).

Use dummy data only when running the audit with a free-tier Gemini key.

## 11. Deployment and production options
**Docker (Postgres):** fill `.env`, then `docker compose up`. The API image is built from the `Dockerfile`.

**Hosted backend (Railway):** build from the `Dockerfile` with a Postgres service and a volume at `/app/data`. Set the keys from `.env.example` plus `DATABASE_URL`, `PORT=8000`, `PUBLIC_BASE_URL`, `TELEGRAM_MODE=webhook`, a random `JWT_SECRET`, `DEMO_MODE=false` and `DEMO_PASSWORD`.
Point a local UI at it with `cd frontend && VITE_API_TARGET=https://<your-app> npm run dev`.
Do not run a local backend with the same bot token in polling mode; it removes the hosted webhook.

**Optional, off by default** (see [`docs/PRODUCTION.md`](docs/PRODUCTION.md)):
- **Temporal**: retried processing workflows and a durable approval-expiry timer. Falls back to inline processing if unreachable.
- **Langfuse**: one trace per reply with the Guard decision as a score. Self-hosted by default; Langfuse Cloud is refused unless explicitly allowed. Only shielded text is sent.
- **Start-up recovery** always runs: it ends expired approvals and answers any message stranded by a restart.

## 12. Known limitations
- Telegram and Instagram have completed live round trips. Instagram used an authorized tester and a fixed reply. Messenger and WhatsApp still await live verification; X remains a design.
- A new chatter joins the newest live approval on a channel, so one bot cannot separate two simultaneous approved cases.
- Agents are a coordinated pipeline on plain Gemini calls, not an agent framework such as Agno.
- Attachments store only the platform reference; files are not downloaded or hashed.
- IFSC branch data and carrier lookups are offline and partial.
- The built-in chat simulator and test shops need no login and are rate-limited to 30 messages a minute in total.
- Postgres, Temporal and Langfuse paths have not been run in the build environment.

## 13. Documentation
- [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md): analysis, jury view, phases and demo run sheet
- [`docs/AUDIT_REPORT.md`](docs/AUDIT_REPORT.md): test and security audit, with findings and fixes
- [`docs/PRODUCTION.md`](docs/PRODUCTION.md): Temporal and Langfuse setup and privacy rules

## Responsible use
Use dummy data and consenting test accounts for the hackathon demonstration. Real case data needs a paid or on-premise model, and engaging suspects with an investigative persona on commercial platforms needs the department's legal authorisation.

---
Team SIDAZ · Sri Manakula Vinayagar Engineering College

### Instagram Direct with Facebook Login

Link the professional account to the Page represented by `META_PAGE_TOKEN`. Set
`INSTAGRAM_ACCOUNT_ID` to the professional account ID, distinct from the Page ID.
Use the same app secret and verification token as Messenger. Configure the Instagram
callback at `<PUBLIC_BASE_URL>/webhooks/meta` and subscribe to messages.
Verify Page access and the instagram_basic and instagram_manage_messages permissions.
Register the tester as a Meta developer using the Facebook profile linked to the sending Instagram account.
Accept the tester invitation under [Developer Settings → Requests](https://developers.facebook.com/settings/developer/requests/).
If the administrator sees a pending invitation but the registered tester sees none, verify the Facebook ID before reissuing the pending invitation.
Follow the [isolated delivery check](docs/INSTAGRAM_APP_REVIEW.md#isolated-delivery-check-for-operators).
The dashboard requires both directions before it reports Connected.
