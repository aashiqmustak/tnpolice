# SIDAZ Sentinel: feature to-do list

Derived from the research comparison (scam-baiting honeypot papers, evidence-reliability work and similar builds).
`[x]` done, `[ ]` to do. Effort: S = hours, M = a day, L = several days.

## A. Before submission (27 Dec)
- [ ] **Hosted checks:** WhatsApp round trip from a real phone; Telegram Connected on the hosted dashboard; confirm Railway has a persistent volume or Postgres (S)
- [~] **Scammer simulator + evaluation table** (`scripts/eval_run.py` written; first run pending): scripted scammers (job, loan, investment, romance, shop); report extraction precision/recall, time to first identifier, mule-account disclosure rate, Guard block rate (M)
- [x] **Intelligence goal tracker:** per conversation, show which identifiers are still missing (UPI, bank account, IFSC, wallet, phone), steer the next question, show a completeness bar (S-M)
- [x] **Scammer-suspicion handling:** detect "are you a bot / send a voice note", choose a safe reply, add human-like reply delays (S)
- [x] **Deception rule:** Guard rule `identity_claim` now blocks (legal sign-off still advised) replies that assert or deny "I am not police / not an AI" answers (S)
- [ ] Refresh test and check counts in README and `docs/AUDIT_REPORT.md` (S)
- [ ] Record backup demo video and evidence screenshots (S)

## B. Next (days)
- [ ] **Persona profiles with memory:** one consistent persona per case, no contradictions in long chats (M)
- [ ] **Attachment handling:** download, SHA-256 hash, decode UPI QR codes, OCR screenshots (M)
- [ ] **Long-con Safety Lab scenarios:** romance, investment, pig-butchering, AI-run scammer (S-M)
- [ ] **Reply utility score:** weigh engagement against risk of revealing personal information before a reply is sent (M)
- [ ] **Victim-complaint intake agent:** interview flow for people reporting a scam (M)
- [ ] Long-running chats: scheduled follow-ups and conversation summarisation (M)
- [ ] Messenger live round trip; Instagram connector (M)

## C. Roadmap (slide only)
- [ ] Timestamping or external anchoring of the audit hash chain (M)
- [ ] Crypto wallet clustering and tracing (L)
- [ ] On-premise or paid model for real case data (M)
- [ ] Integration with national cybercrime portal and bank freeze requests (L)
- [ ] Tamil user interface, district map, trend views, conversation replay (L)
- [ ] Run Temporal and Langfuse against real servers; Docker/Postgres smoke test (S)
- [ ] X (Twitter) DM connector (L)

## D. Already built
- [x] Case, approval, expiry, message limit, takeover, pause, stop
- [x] Telegram (live), WhatsApp and Messenger (coded, signature-tested)
- [x] Website agent on test shops, CAPTCHA stop
- [x] Extraction, privacy shield, quote check
- [x] Policy Guard with Tamil and Tanglish rules
- [x] Correlation, graph, suspect profiles, agent trace
- [x] Reports with SHA-256, draft BSA Section 63 annex, Action Packs
- [x] Hash-chained audit log, tamper demo, Safety Lab
- [x] Optional Temporal and Langfuse, start-up recovery, login throttle, CORS allow-list
