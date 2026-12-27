"""Instagram Direct through Messenger Platform with Facebook Login."""
import httpx

from ..config import settings
from .base import Connector, DeliveryResult, InMsg


class InstagramConnector(Connector):
    platform = "instagram"

    @property
    def configured(self) -> bool:
        return bool(settings.instagram_account_id.isdecimal() and settings.meta_app_secret
                    and settings.meta_page_token and settings.meta_verify_token)

    def _client(self):
        return httpx.AsyncClient(
            base_url=f"https://graph.facebook.com/{settings.meta_graph_version}/",
            headers={"Authorization": f"Bearer {settings.meta_page_token}"}, timeout=20,
        )

    async def connect(self) -> dict:
        if not self.configured:
            return {"status": "Pending", "note": "Set INSTAGRAM_ACCOUNT_ID and shared Meta credentials."}
        try:
            async with self._client() as client:
                response = await client.get(settings.instagram_account_id, params={"fields": "id,username"})
                response.raise_for_status()
                account = response.json()
                if not isinstance(account, dict) or account.get("id") != settings.instagram_account_id:
                    return {"status": "Error", "note": "Check the Instagram account linked to this Page."}
        except (httpx.HTTPError, ValueError):
            return {"status": "Error", "note": "Cannot verify Instagram account. Check Page token and permissions."}
        return {"status": "Pending", "note": "Instagram account verified."}

    status = connect

    def receive(self, payload: dict) -> list[InMsg]:
        out = []
        account = settings.instagram_account_id
        if not self.configured or payload.get("object") != "instagram":
            return out
        for entry in payload.get("entry") or []:
            if str(entry.get("id")) != account:
                continue
            for event in entry.get("messaging") or []:
                msg = event.get("message") or {}
                sender = (event.get("sender") or {}).get("id")
                if (not isinstance(sender, str) or not sender.isdecimal() or sender == account or (event.get("recipient") or {}).get("id") != account
                        or not msg.get("mid") or msg.get("is_echo") or msg.get("is_deleted")):
                    continue
                files = [f"instagram:{item.get('type', 'file')}:{msg['mid']}"[:256]
                         for item in msg.get("attachments") or []]
                if msg.get("text") or files:
                    out.append(InMsg(sender, msg["mid"], msg.get("text") or "[attachment]",
                                     f"Instagram user {sender[-4:]}", event, files))
        return out

    async def send(self, external_conv_id: str, text: str) -> DeliveryResult:
        if not self.configured or not external_conv_id.isdecimal():
            return DeliveryResult(False, error="Instagram account or recipient unavailable")
        try:
            async with self._client() as client:
                response = await client.post("me/messages", json={
                    "recipient": {"id": external_conv_id}, "message": {"text": text},
                })
                response.raise_for_status()
                mid = response.json().get("message_id")
                if mid:
                    return DeliveryResult(True, mid)
        except httpx.HTTPStatusError as exc:
            return DeliveryResult(False, error=f"Instagram HTTP {exc.response.status_code}")
        except (httpx.HTTPError, ValueError):
            return DeliveryResult(False, error="Instagram delivery failed")
        return DeliveryResult(False, error="Instagram returned no message ID")

    def capabilities(self) -> dict:
        return {"initiate_chat": False, "reason": "Replies only", "attachments": "inbound references"}
