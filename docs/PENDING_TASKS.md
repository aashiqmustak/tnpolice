# SIDAZ Sentinel: pending tasks

Updated 27 Dec 2026. Full feature list: `docs/FEATURE_TODO.md`.

## Needs the team (phone, accounts, organisers)
- [ ] WhatsApp round trip: verify the phone under "To" in WhatsApp API Setup, approve a WhatsApp case, send a message, confirm Connected on the hosted dashboard
- [ ] Telegram round trip on the hosted dashboard (approve a case, message the bot, confirm Connected)
- [ ] Messenger live setup: Meta roles, Page token, webhook subscription to `messages`, then a round trip
- [ ] Instagram: confirm it works against Meta (public access and live model replies are unverified)
- [ ] Ask organisers: live demo or video, presentation date, test accounts for X
- [ ] Record backup demo video and evidence screenshots
- [ ] Rotate the leaked AURUM project secrets (Gmail app password, R2 keys, WhatsApp token, gold API key)
- [ ] Legal sign-off on the agent's persona and deception policy
- [ ] Replace the temporary 24-hour WhatsApp token with a permanent one before the demo

## Code and docs
- [ ] Confirm Railway has a persistent volume or Postgres (hosted data may reset on redeploy)
- [ ] Refresh test and check counts in `README.md` (says 61 tests; now 90 passed, 1 skipped) and `docs/AUDIT_REPORT.md`
- [ ] Rerun the live evaluation (`scripts/eval_run.py`) on a larger, independently labelled set, reported per language
- [ ] Measure median message-to-reply time (abstract lists it as "to be measured")
- [ ] Add the problem statement number to the abstract if the format needs it

## Next features (days)
- [ ] Persona profiles with memory
- [ ] Attachment handling: hash, decode UPI QR codes, OCR screenshots
- [ ] Long-con Safety Lab scenarios (romance, investment, pig-butchering)
- [ ] Reply utility score
- [ ] Victim-complaint intake agent
- [ ] Scheduled follow-ups and conversation summarisation

## Roadmap (slides only)
- [ ] Audit-chain timestamping, crypto wallet tracing, on-premise model, national portal integration
- [ ] Tamil user interface, district map, trends, conversation replay
- [ ] Temporal and Langfuse against real servers; Docker/Postgres smoke test
- [ ] X (Twitter) DM connector
