"""WhatsApp Business Cloud API (Meta). Same signed-webhook scheme as Messenger; replies go through the Graph `messages` edge."""
import httpx

from ..config import settings
from .base import Connector, DeliveryResult, InMsg


class WhatsAppConnector(Connector):
    platform = "whatsapp"

    @property
    def configured(self) -> bool:
        return bool(settings.whatsapp_token and settings.whatsapp_phone_number_id and settings.meta_app_secret)

    async def connect(self) -> dict:
        if not self.configured:
            return {"status": "Pending", "note": "WHATSAPP_TOKEN / WHATSAPP_PHONE_NUMBER_ID / META_APP_SECRET not set."}
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.get(f"https://graph.facebook.com/{settings.meta_graph_version}/{settings.whatsapp_phone_number_id}",
                                params={"fields": "display_phone_number,verified_name"}, headers={"Authorization": f"Bearer {settings.whatsapp_token}"})
            if r.status_code != 200:
                return {"status": "Error", "note": r.json().get("error", {}).get("message", "Graph API error")}
            return {"status": "Pending", "note": "Token and phone number ID valid. Shows Connected after a real round trip."}
        except Exception as e:  # noqa: BLE001
            return {"status": "Error", "note": str(e)}

    def receive(self, payload: dict) -> list[InMsg]:
        out = []
        for entry in payload.get("entry", []):
            for ch in entry.get("changes", []):
                v = ch.get("value") or {}
                names = {c.get("wa_id"): (c.get("profile") or {}).get("name", "") for c in v.get("contacts") or []}
                for m in v.get("messages") or []:
                    kind = m.get("type", "text")
                    text = (m.get("text") or {}).get("body", "") if kind == "text" else ""
                    files = [] if kind == "text" else [f"whatsapp:{kind}:{(m.get(kind) or {}).get('id', '')}"[:256]]
                    if not (text or files):
                        continue
                    sender = m.get("from", "")
                    out.append(InMsg(sender, m.get("id", ""), text or "[attachment]", names.get(sender) or f"WhatsApp user ...{sender[-4:]}", m, files))
        return out

    async def send(self, external_conv_id: str, text: str) -> DeliveryResult:
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.post(f"https://graph.facebook.com/{settings.meta_graph_version}/{settings.whatsapp_phone_number_id}/messages",
                                 headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
                                 json={"messaging_product": "whatsapp", "to": external_conv_id, "type": "text", "text": {"body": text}})
            data = r.json()
            if r.status_code != 200:
                return DeliveryResult(False, error=data.get("error", {}).get("message", f"HTTP {r.status_code}"))
            return DeliveryResult(True, ((data.get("messages") or [{}])[0]).get("id", ""))
        except Exception as e:  # noqa: BLE001
            return DeliveryResult(False, error=str(e))

    async def status(self) -> dict:
        return await self.connect()

    def capabilities(self) -> dict:
        return {"initiate_chat": False, "reason": "Free-form replies allowed only within 24h of the other party's last message.", "attachments": "reference only"}
