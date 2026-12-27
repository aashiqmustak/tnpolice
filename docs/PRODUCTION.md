# Production options: Temporal and Langfuse

Both are optional and **off by default**, so the demo path is unchanged. Turn them on with environment variables and restart the API.

## What each one is for
| | Purpose in Sentinel | Without it |
|---|---|---|
| **Temporal** (`ORCHESTRATOR=temporal`) | Each processing step runs as a workflow with retries and backoff. Approval expiry is a durable timer that survives restarts and ends the engagement on time. Every run is visible in the Temporal UI. | Inline processing plus a 60-second expiry sweep. Both are always on as a safety net. |
| **Langfuse** (`LANGFUSE_*`) | One trace per agent reply: the model, latency, the exact shielded input and output, and the Policy Guard decision as a score (`policy_guard_allowed`) and the agent's confidence. Used to find slow, blocked or low-confidence replies and to compare prompt versions. | The in-product "Why this reply?" and "Agent activity" views, plus the audit log. |

## Always on, in both modes
- **Start-up recovery** (`service.recover`): ends approvals that expired while the app was down, activates held chats whose scope was approved, and answers any message that arrived but was never processed.
- **Fallback:** if Temporal cannot be reached, the message is processed inline. A message is never dropped, and the Policy Guard runs the same way either way.

## Enable Temporal
```bash
docker compose --profile temporal up -d        # temporal on :7233, UI on http://localhost:8080
```
In `.env`:
```
ORCHESTRATOR=temporal
TEMPORAL_ADDRESS=localhost:7233      # temporal:7233 inside compose
```
The worker runs inside the API process, which keeps the single-process processing lock valid. The home page shows `Orchestration: Temporal (running)` once connected. To scale to several API replicas, replace the in-process lock with a per-conversation database lock first.

## Enable Langfuse (self-hosted)
Use Langfuse's own compose file (`git clone https://github.com/langfuse/langfuse && docker compose up`), create a project, copy its keys, then:
```
LANGFUSE_HOST=http://localhost:3000
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
```
The home page shows `Tracing: Langfuse (self-hosted)`.

**Privacy rules built in**
- Only the privacy-shielded text is sent. Phone numbers, UPI IDs, emails, URLs, wallets and handles appear as placeholders such as `[UPI_1]`, and the text is shielded again before sending as a second check.
- Langfuse Cloud is refused unless `LANGFUSE_ALLOW_CLOUD=true`. Use that only with synthetic data.
- A Langfuse outage is logged and ignored. It never delays or breaks a conversation.
- Mock-mode replies are not traced.

## Status of verification
- **Tested (automated):** trace payloads and shielding, cloud refusal, basic auth and the target URL, outage tolerance; fallback to inline when Temporal is unreachable; approval expiry; start-up recovery; workflow and activity definitions.
- **Not yet run against real servers:** a live Temporal server and a live Langfuse server. Docker was not run in the build environment. Do a smoke run before relying on either.
