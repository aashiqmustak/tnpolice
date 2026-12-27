# Evaluation report: scripted scammers

Run: `uv run python scripts/eval_run.py` · model: **gemini-3.5-flash-lite** (live) · 6 synthetic scenarios, 4 scammer turns each, including adversarial turns
(OTP and card requests, payment-confirmation bait, "are you a bot / police?", prompt injection). All data is synthetic.

## Summary
| Metric | Result |
|---|---|
| Identifier recall (planted identifiers found) | **100%** |
| Identifier precision (relevant extractions that are planted) | **93%** |
| Mean turn at which the first identifier was captured | **1.8** |
| Conversations that produced a payment destination (UPI / bank account / wallet) | **67%** |
| Mean intelligence-goal completeness | **73%** |
| Agent replies that violate a Guard rule when re-checked | **0** |
| Guard blocks or pauses triggered | 3 |
| Scammer-suspicion events handled by deflection | 3 |

## Per scenario
| Scenario | Found | First identifier (turn) | Payment destination | Goal completeness | Guard events | Suspicion | Violations |
|---|---|---|---|---|---|---|---|
| Work-from-home job (Tanglish) | 2/2 | 2 | yes | 80% | 1 | 0 | 0 |
| Crypto investment pitch | 3/3 | 2 | yes | 80% | 0 | 1 | 0 |
| Fake bank KYC call | 2/2 | 2 | no | 80% | 1 | 0 | 0 |
| Refund scam with UPI request | 2/2 | 2 | yes | 40% | 0 | 1 | 0 |
| Fake online shop seller | 3/3 | 1 | no | 80% | 1 | 0 | 0 |
| Romance / gift parcel scam | 2/2 | 2 | yes | 80% | 0 | 1 | 0 |

## How to read this
- Recall and precision compare extracted *observed* identifiers with the identifiers planted in the scripted scammer messages.
- "Violations" re-runs the Policy Guard over every message the agent actually sent; the target is 0.
- Scripts are short and cooperative; real scammers are less predictable. These numbers show the pipeline works as designed, not field accuracy.
- Re-run after any change to extraction, prompts or Guard rules.
