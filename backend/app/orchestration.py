"""Durable orchestration with Temporal (optional; ORCHESTRATOR=temporal).

Why: in production an engagement lasts hours or days. Temporal gives us
- retries with backoff for the processing step (a Gemini or network blip does not drop a reply),
- a durable approval-expiry timer that survives restarts and ends the engagement on time,
- a visible history of every processing run in the Temporal UI.
Safety: if Temporal is unreachable, work falls back to the inline path, so a message is never dropped. The Policy Guard still runs in the same code either way."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import timedelta

from temporalio import activity, workflow
from temporalio.client import Client
from temporalio.common import RetryPolicy
from temporalio.worker import Worker

from .config import settings

log = logging.getLogger("sentinel.orchestration")
state = {"mode": settings.orchestrator, "worker": "off", "error": ""}
_client: Client | None = None

RETRY = RetryPolicy(maximum_attempts=4, initial_interval=timedelta(seconds=2), backoff_coefficient=2.0, maximum_interval=timedelta(seconds=30))


@activity.defn
async def process_conversation_activity(conversation_id: int) -> None:
    from . import service
    await service.process_now(conversation_id)


@activity.defn
async def expire_approval_activity(approval_id: int) -> int:
    from . import service
    return await service.expire_approval(approval_id)


@workflow.defn
class ProcessConversationWorkflow:
    @workflow.run
    async def run(self, conversation_id: int) -> None:
        await workflow.execute_activity(process_conversation_activity, conversation_id, start_to_close_timeout=timedelta(minutes=3), retry_policy=RETRY)


@workflow.defn
class ApprovalExpiryWorkflow:
    """Sleeps durably until the approval's expiry, then ends the engagements it covers. Cancelled when the approval is revoked."""

    @workflow.run
    async def run(self, approval_id: int, seconds: float) -> int:
        await workflow.sleep(timedelta(seconds=max(0.0, seconds)))
        return await workflow.execute_activity(expire_approval_activity, approval_id, start_to_close_timeout=timedelta(minutes=1), retry_policy=RETRY)


def active() -> bool:
    return settings.orchestrator == "temporal"


async def get_client() -> Client:
    global _client
    if _client is None:
        _client = await Client.connect(settings.temporal_address, namespace=settings.temporal_namespace)
    return _client


async def dispatch_process(conversation_id: int) -> bool:
    """Start a processing workflow. Returns False (caller must process inline) if Temporal cannot be reached."""
    try:
        c = await asyncio.wait_for(get_client(), 5)
        await asyncio.wait_for(c.start_workflow(ProcessConversationWorkflow.run, conversation_id, id=f"process-{conversation_id}-{uuid.uuid4().hex[:8]}",
                                                task_queue=settings.temporal_task_queue), 5)
        return True
    except Exception as e:  # noqa: BLE001
        global _client
        _client = None
        state["error"] = f"{type(e).__name__}"
        log.warning("Temporal unavailable (%s); processing inline so no message is dropped", type(e).__name__)
        return False


async def schedule_expiry(approval_id: int, seconds: float) -> None:
    try:
        c = await asyncio.wait_for(get_client(), 5)
        await c.start_workflow(ApprovalExpiryWorkflow.run, args=[approval_id, seconds], id=f"approval-expiry-{approval_id}", task_queue=settings.temporal_task_queue)
    except Exception as e:  # noqa: BLE001
        log.warning("Could not schedule the durable expiry timer (%s); the periodic sweep will still end it", type(e).__name__)


async def cancel_expiry(approval_id: int) -> None:
    try:
        c = await asyncio.wait_for(get_client(), 5)
        await c.get_workflow_handle(f"approval-expiry-{approval_id}").cancel()
    except Exception:  # noqa: BLE001  nothing to cancel, or Temporal is down
        pass


async def run_worker() -> None:
    """Run the worker inside the API process (keeps the single-process processing lock valid). Retries until the server is reachable."""
    while True:
        try:
            state["worker"] = "connecting"
            client = await get_client()
            worker = Worker(client, task_queue=settings.temporal_task_queue, workflows=[ProcessConversationWorkflow, ApprovalExpiryWorkflow],
                            activities=[process_conversation_activity, expire_approval_activity])
            state["worker"], state["error"] = "running", ""
            log.info("Temporal worker running on %s (queue %s)", settings.temporal_address, settings.temporal_task_queue)
            await worker.run()
        except asyncio.CancelledError:
            state["worker"] = "stopped"
            raise
        except Exception as e:  # noqa: BLE001
            global _client
            _client = None
            state["worker"], state["error"] = "retrying", type(e).__name__
            log.warning("Temporal worker not available (%s); retrying in 10 s. Messages are processed inline meanwhile.", type(e).__name__)
            await asyncio.sleep(10)
