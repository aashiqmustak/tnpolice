"""Web Chat simulator: always available, clearly labelled 'Simulator', never counted as a live integration."""
import uuid

from .base import Connector, DeliveryResult, InMsg


class WebChatConnector(Connector):
    platform = "webchat"

    async def connect(self) -> dict:
        return {"status": "Simulator", "note": "Built-in test channel; not a live platform."}

    def receive(self, payload: dict) -> list[InMsg]:
        text = (payload.get("text") or "").strip()
        sess = payload.get("session") or ""
        if not text or not sess:
            return []
        return [InMsg(sess, uuid.uuid4().hex[:12], text, payload.get("name", "Tester"), payload)]

    async def send(self, external_conv_id: str, text: str) -> DeliveryResult:
        return DeliveryResult(True, uuid.uuid4().hex[:12])  # the simulator page polls the DB

    async def status(self) -> dict:
        return {"status": "Simulator"}

    def capabilities(self) -> dict:
        return {"initiate_chat": False, "attachments": False, "history": "stored locally"}
