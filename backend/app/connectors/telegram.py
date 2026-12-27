"""Telegram Bot API connector (official API only). Supports webhook (secret-token header) or long polling."""
import asyncio
import logging

import httpx

from ..config import settings
from .base import Connector, DeliveryResult, InMsg

log = logging.getLogger("sentinel.telegram")


class TelegramConnector(Connector):
    platform = "telegram"

    @property
    def base(self) -> str:
        return f"https://api.telegram.org/bot{settings.telegram_token}"

    @property
    def configured(self) -> bool:
        return bool(settings.telegram_token)

    async def _call(self, method: str, **params) -> dict:
        async with httpx.AsyncClient(timeout=40) as c:
            r = await c.post(f"{self.base}/{method}", json=params)
            data = r.json()
        if not data.get("ok"):
            raise RuntimeError(data.get("description", "Telegram error"))
        return data["result"]

    async def connect(self) -> dict:
        if not self.configured:
            return {"status": "Pending", "note": "TELEGRAM_BOT_TOKEN not set."}
        try:
            me = await self._call("getMe")
            if settings.telegram_mode == "webhook" and settings.public_base_url:
                await self._call("setWebhook", url=f"{settings.public_base_url}/webhooks/telegram",
                                 secret_token=settings.telegram_secret, allowed_updates=["message"])
                mode = "webhook"
            else:
                await self._call("deleteWebhook", drop_pending_updates=False)
                mode = "polling"
            return {"status": "Pending", "bot": me.get("username"), "mode": mode,
                    "note": f"Bot @{me.get('username')} reachable ({mode}). Shows Connected after a real message is received and answered."}
        except Exception as e:  # noqa: BLE001
            return {"status": "Error", "note": str(e)}

    def receive(self, payload: dict) -> list[InMsg]:
        msg = payload.get("message") or {}
        files = []
        for kind in ("photo", "document", "audio", "voice", "video"):
            v = msg.get(kind)
            if v:
                item = v[-1] if isinstance(v, list) else v  # photos arrive as several sizes; keep the largest
                files.append(f"telegram:{kind}:{item.get('file_id', '')}"[:256])
        text = msg.get("text") or msg.get("caption") or ("[attachment]" if files else "")
        chat = msg.get("chat") or {}
        if not text or not chat.get("id") or (msg.get("from") or {}).get("is_bot"):
            return []
        frm = msg.get("from") or {}
        name = " ".join(x for x in (frm.get("first_name"), frm.get("last_name")) if x) or chat.get("title", "")
        if frm.get("username"):
            name = f"{name} (@{frm['username']})".strip()
        return [InMsg(str(chat["id"]), str(msg.get("message_id")), text, name, payload, files)]

    async def send(self, external_conv_id: str, text: str) -> DeliveryResult:
        try:
            res = await self._call("sendMessage", chat_id=int(external_conv_id), text=text)
            return DeliveryResult(True, str(res.get("message_id")))
        except Exception as e:  # noqa: BLE001
            return DeliveryResult(False, error=str(e))

    async def status(self) -> dict:
        return await self.connect()

    def capabilities(self) -> dict:
        return {"initiate_chat": False, "reason": "A Telegram bot cannot start a chat; the other party must press Start.", "attachments": "planned"}

    async def poll_forever(self, handler) -> None:
        offset = 0
        while True:
            try:
                async with httpx.AsyncClient(timeout=45) as c:
                    r = await c.post(f"{self.base}/getUpdates", json={"offset": offset, "timeout": 25, "allowed_updates": ["message"]})
                    data = r.json()
                if not data.get("ok"):
                    log.warning("getUpdates: %s", data.get("description"))
                    await asyncio.sleep(5)
                    continue
                for upd in data["result"]:
                    offset = upd["update_id"] + 1
                    try:
                        await handler(upd)
                    except Exception:  # noqa: BLE001
                        log.exception("handling telegram update failed")
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("telegram polling error: %s", e)
                await asyncio.sleep(5)
