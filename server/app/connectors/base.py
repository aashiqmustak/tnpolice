from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class InMsg:
    external_conv_id: str
    external_msg_id: str
    text: str
    display_name: str = ""
    raw: dict = field(default_factory=dict)
    attachments: list[str] = field(default_factory=list)  # platform file references; files are not downloaded


@dataclass
class DeliveryResult:
    ok: bool
    external_msg_id: str = ""
    error: str = ""


class Connector:
    """Agents never call platform APIs; they only talk to this interface."""
    platform = "base"

    async def connect(self) -> dict: ...
    def receive(self, payload: dict) -> list[InMsg]: ...
    async def send(self, external_conv_id: str, text: str) -> DeliveryResult: ...
    async def status(self) -> dict: ...
    def capabilities(self) -> dict: ...

    async def history(self, external_conv_id: str) -> list[dict]:
        """What this system has itself stored; platforms are not queried."""
        from sqlalchemy import select

        from ..models import Conversation, Message, PlatformAccount, Session

        async with Session() as s:
            q = (select(Message).join(Conversation, Message.conversation_id == Conversation.id)
                 .join(PlatformAccount, Conversation.platform_account_id == PlatformAccount.id)
                 .where(PlatformAccount.platform == self.platform, Conversation.external_id == external_conv_id).order_by(Message.id))
            return [{"direction": m.direction, "text": m.text, "sent_at": m.sent_at.isoformat()} for m in (await s.execute(q)).scalars()]

    def attachments(self, message: InMsg) -> list[str]:
        return message.attachments
