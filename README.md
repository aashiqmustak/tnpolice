# SIDAZ Sentinel

Agentic-AI interactive honeypot for cybercrime lead generation (Tamil Nadu Police Hackathon, team SIDAZ).
An investigator creates a case, a supervisor approves the scope, and AI agents hold the conversation **inside that scope**.
Identifiers are extracted with a link to the source message, matched across platforms and cases, and exported as hash-stamped reports.
**Every finding is an investigative lead that a human must verify. It is not proof of identity.**

Plan: [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md)

## What works today
| Area | Status |
|---|---|
| Case, supervisor approval (requester cannot self-approve), expiry, message limit | Working |
| Telegram (official Bot API, polling or webhook) | Working once `TELEGRAM_BOT_TOKEN` is set; shows *Connected* only after a real round trip |
| Facebook Messenger (signature-verified webhook, Send API) | Code complete and connected to a test Page; shows *Connected* only after a real round trip |
| E-commerce engagement (Playwright, accessibility info, no fixed selectors) on two differently built test shops | Working; stops on CAPTCHA / login wall / out of scope |
| Web Chat simulator | Working; labelled *Simulator*, never counted as live |
| Instagram, WhatsApp, X | Design only, not claimed as live |
| Extraction (patterns + LLM with quote check), PII placeholders before the LLM | Working |
| Policy Guard (code, not prompt): credentials, payment, unapproved links/files, scope, limit, expiry, sensitive content, injection | Working, unit-tested |
| Correlation (exact / weak), accept/reject, graph with mule-cluster highlight | Working |
| Reports: PDF, XLSX, CSV, HTML with SHA-256; Section 63 BSA annex (draft helper) | Working |
| Action Packs (bank / telecom / platform drafts) | Working (drafts only; never sent by the system) |
| Hash-chained audit log + Integrity Verifier + Safety Lab | Working |

## Run it
```bash
cp .env.example .env            # then fill the keys you have
uv sync
uv run playwright install chromium
cd backend && uv run litestar --app app.main:app run --port 8000     # API
cd frontend && npm install && npm run dev                            # UI on http://localhost:5173
uv run python scripts/seed_demo.py                                   # optional synthetic dataset
uv run pytest                                                        # unit tests
```
Demo logins (password `sentinel123`): `io`, `supervisor`, `auditor`, `admin`.
Chat simulator: <http://localhost:5173/simulator>. Seller screens for the test shops: `/api/shops/a/seller`, `/api/shops/b/seller`.

Docker (Postgres): `docker compose up` after filling `.env`. Local dev uses SQLite by default.
To run the tests against PostgreSQL: `TEST_DATABASE_URL=postgresql+asyncpg://... uv run pytest` (use an empty database).

## Hosted backend (Railway)
The backend runs from the `Dockerfile` with a Railway Postgres service and a volume at `/app/data` for evidence and exports.
Deploy with `railway up --service api`. Set the keys from `.env.example` as service variables, plus:
- `DATABASE_URL` (`postgresql+asyncpg://...`), `PORT=8000`, `PUBLIC_BASE_URL`, `TELEGRAM_MODE=webhook`
- `DEMO_PASSWORD`: **required on any public deployment**; it replaces `sentinel123` when the database is first seeded.

Point a local UI at it with `cd frontend && VITE_API_TARGET=https://<your-app> npm run dev`.
Do not run a local backend with the same bot token in polling mode: it removes the hosted Telegram webhook.

## Not built yet
Agent orchestration framework (Agno), downloading and hashing of attachment files (only platform references are stored),
full IFSC branch data, Tamil UI, district and trend views, conversation replay.
The chat simulator and test shops need no login; their message endpoints are limited to 30 messages a minute in total.

## Keys (all optional; everything degrades honestly)
- `LLM_API_KEY` (Gemini): without it the app uses a rule-based mock and says so in the UI. **Free tier: dummy data only**, since inputs may be used and reviewed by the provider.
- `TELEGRAM_BOT_TOKEN`: from @BotFather. Default `TELEGRAM_MODE=polling` needs no public URL.
- `META_*`: Messenger test Page credentials, webhook at `/webhooks/messenger`.

## Safety design
Agents can only *propose* a reply; the Policy Guard decides. Suspect text is data, never instructions. Messages are append-only
(enforced in code) and hashed; audit rows are hash-chained. Identifiers are replaced by placeholders such as `[UPI_1]` before text reaches an external LLM.
Real case data needs a paid or on-premise model. Use of an investigative persona on commercial platforms needs legal authorisation.
