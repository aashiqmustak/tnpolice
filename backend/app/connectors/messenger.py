"""Facebook Messenger via the Meta Messenger Platform (test Page). Signature-verified webhook, Send API replies."""
import hashlib
import hmac

import httpx

from ..config import settings
from .base import Connector, DeliveryResult, InMsg


def verify_signature(raw_body: bytes, header: str) -> bool:
    if not settings.meta_app_secret or not header.startswith("sha256="):
        return False
    expected = hmac.new(settings.meta_app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[7:])


class MessengerConnector(Connector):
    platform = "messenger"

    @property
    def configured(self) -> bool:
        return bool(settings.meta_page_token and settings.meta_app_secret)

    async def connect(self) -> dict:
        if not self.configured:
            return {"status": "Pending", "note": "META_APP_SECRET / META_PAGE_TOKEN not set."}
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.get(f"https://graph.facebook.com/{settings.meta_graph_version}/me/messenger_profile",
                                params={"fields": "greeting", "access_token": settings.meta_page_token})  # needs only pages_messaging
            if r.status_code != 200:
                return {"status": "Error", "note": r.json().get("error", {}).get("message", "Graph API error")}
            return {"status": "Pending", "note": "Page token valid. Shows Connected after a real round trip."}
        except Exception as e:  # noqa: BLE001
            return {"status": "Error", "note": str(e)}

    def receive(self, payload: dict) -> list[InMsg]:
        out = []
        for entry in payload.get("entry", []):
            for ev in entry.get("messaging", []):
                m = ev.get("message") or {}
                files = [f"messenger:{a.get('type', 'file')}:{(a.get('payload') or {}).get('url', '')}"[:256] for a in m.get("attachments") or []]
                if m.get("is_echo") or not (m.get("text") or files):
                    continue
                psid = ev["sender"]["id"]
                out.append(InMsg(psid, m.get("mid", ""), m.get("text") or "[attachment]", f"Messenger user {psid[-4:]}", ev, files))
        return out

    async def send(self, external_conv_id: str, text: str) -> DeliveryResult:
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.post(
                    f"https://graph.facebook.com/{settings.meta_graph_version}/me/messages",
                    params={"access_token": settings.meta_page_token},
                    json={"recipient": {"id": external_conv_id}, "messaging_type": "RESPONSE", "message": {"text": text}},
                )
            data = r.json()
            if r.status_code != 200:
                return DeliveryResult(False, error=data.get("error", {}).get("message", f"HTTP {r.status_code}"))
            return DeliveryResult(True, data.get("message_id", ""))
        except Exception as e:  # noqa: BLE001
            return DeliveryResult(False, error=str(e))

    async def status(self) -> dict:
        return await self.connect()

    def capabilities(self) -> dict:
        return {"initiate_chat": False, "reason": "Replies allowed only inside the ~24h messaging window.", "attachments": "planned"}
