"""Database models. Messages and audit rows are append-only (enforced below)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text, event, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .config import settings


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(32))  # io | supervisor | auditor | admin
    rank: Mapped[str] = mapped_column(String(64), default="")
    password_hash: Mapped[str] = mapped_column(String(256))


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(64), unique=True)
    complaint_ref: Mapped[str] = mapped_column(String(128), default="")
    ncrp_ref: Mapped[str] = mapped_column(String(128), default="")
    category: Mapped[str] = mapped_column(String(64), default="other")
    subject_handle: Mapped[str] = mapped_column(String(256), default="")
    subject_phone: Mapped[str] = mapped_column(String(32), default="")
    subject_url: Mapped[str] = mapped_column(String(512), default="")  # website URL, where applicable
    background: Mapped[str] = mapped_column(Text, default="")
    earlier_refs: Mapped[str] = mapped_column(Text, default="")
    district: Mapped[str] = mapped_column(String(64), default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class PlatformAccount(Base):
    __tablename__ = "platform_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    platform: Mapped[str] = mapped_column(String(32))  # telegram|messenger|webchat|instagram|whatsapp|x|web
    label: Mapped[str] = mapped_column(String(128))
    # Pending | Connected | Restricted | Error | Simulator | Design only
    status: Mapped[str] = mapped_column(String(32), default="Pending")
    status_note: Mapped[str] = mapped_column(String(256), default="")
    verified_inbound: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_outbound: Mapped[bool] = mapped_column(Boolean, default=False)


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    account_id: Mapped[int] = mapped_column(ForeignKey("platform_accounts.id"))
    test_message_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    objective: Mapped[str] = mapped_column(Text)
    persona: Mapped[str] = mapped_column(Text, default="")
    allowed_domains: Mapped[list] = mapped_column(JSON, default=list)
    message_limit: Mapped[int] = mapped_column(Integer, default=40)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="Requested")  # Requested|Approved|Rejected|Revoked
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id"), nullable=True)
    approval_id: Mapped[int | None] = mapped_column(ForeignKey("approvals.id"), nullable=True)
    platform_account_id: Mapped[int] = mapped_column(ForeignKey("platform_accounts.id"))
    external_id: Mapped[str] = mapped_column(String(128))
    display_name: Mapped[str] = mapped_column(String(128), default="")
    # Pending Approval | Active | Paused | Completed | Failed
    state: Mapped[str] = mapped_column(String(24), default="Pending Approval")
    state_reason: Mapped[str] = mapped_column(String(256), default="")
    delivery_test: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    taken_over: Mapped[bool] = mapped_column(Boolean, default=False)
    last_processed_msg_id: Mapped[int] = mapped_column(Integer, default=0)
    failure_count: Mapped[int] = mapped_column(Integer, default=0)
    suggested_fraud_type: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation")


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    external_msg_id: Mapped[str] = mapped_column(Text, default="")
    direction: Mapped[str] = mapped_column(String(8))  # in | out
    sender_type: Mapped[str] = mapped_column(String(16))  # suspect | agent | investigator
    text: Mapped[str] = mapped_column(Text)
    raw_json: Mapped[dict] = mapped_column(JSON, default=dict)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    delivery_status: Mapped[str] = mapped_column(String(32), default="received")
    sha256: Mapped[str] = mapped_column(String(64))
    # AI/investigator annotations live in separate rows (agent_notes); the message itself is never changed.
    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class AgentEvent(Base):
    """One step by one named agent (or the Policy Guard), so the investigator can see who did what and what was handed on."""
    __tablename__ = "agent_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    message_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)  # the inbound message that triggered the step
    agent: Mapped[str] = mapped_column(String(48))
    action: Mapped[str] = mapped_column(String(256))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    handoff_to: Mapped[str] = mapped_column(String(48), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AgentNote(Base):
    """AI reasoning for an outbound message, and translations/summaries; kept apart from the evidence."""
    __tablename__ = "agent_notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    message_id: Mapped[int | None] = mapped_column(ForeignKey("messages.id"), nullable=True)
    intent: Mapped[str] = mapped_column(String(128), default="")
    next_goal: Mapped[str] = mapped_column(String(256), default="")
    reason: Mapped[str] = mapped_column(Text, default="")
    new_facts: Mapped[list] = mapped_column(JSON, default=list)
    contradictions: Mapped[list] = mapped_column(JSON, default=list)
    proposed_reply: Mapped[str] = mapped_column(Text, default="")
    llm_input_preview: Mapped[str] = mapped_column(Text, default="")  # text as sent to the LLM (PII shield view)
    llm_mode: Mapped[str] = mapped_column(String(16), default="")
    guard_action: Mapped[str] = mapped_column(String(16), default="allow")
    guard_rule: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Attachment(Base):
    __tablename__ = "attachments"
    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"))
    file_ref: Mapped[str] = mapped_column(String(256))
    sha256: Mapped[str] = mapped_column(String(64), default="")


class Indicator(Base):
    __tablename__ = "indicators"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id"))
    type: Mapped[str] = mapped_column(String(24))
    value: Mapped[str] = mapped_column(String(512))
    normalised: Mapped[str] = mapped_column(String(512), index=True)
    label: Mapped[str] = mapped_column(String(24), default="observed")  # observed | claim | inference
    quote: Mapped[str] = mapped_column(String(512), default="")
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    review_status: Mapped[str] = mapped_column(String(16), default="Pending")  # Pending|Accepted|Rejected
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    enrichment: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Link(Base):
    __tablename__ = "links"
    id: Mapped[int] = mapped_column(primary_key=True)
    indicator_a: Mapped[int] = mapped_column(ForeignKey("indicators.id"))
    indicator_b: Mapped[int] = mapped_column(ForeignKey("indicators.id"))
    strength: Mapped[str] = mapped_column(String(16))  # exact | weak
    score: Mapped[float] = mapped_column(Float, default=1.0)
    reason: Mapped[str] = mapped_column(String(512))
    decision: Mapped[str] = mapped_column(String(16), default="Pending")
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Finding(Base):
    __tablename__ = "findings"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int | None] = mapped_column(ForeignKey("conversations.id"), nullable=True, index=True)
    # guard_block | injection | contradiction | alert | fraud_pattern | note
    type: Mapped[str] = mapped_column(String(24))
    severity: Mapped[str] = mapped_column(String(12), default="info")  # info | warn | critical
    text: Mapped[str] = mapped_column(Text)
    evidence_message_ids: Mapped[list] = mapped_column(JSON, default=list)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(64))
    target: Mapped[str] = mapped_column(String(128), default="")
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    time: Mapped[str] = mapped_column(String(40))
    previous_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class Export(Base):
    __tablename__ = "exports"
    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    format: Mapped[str] = mapped_column(String(16))
    filename: Mapped[str] = mapped_column(String(256))
    sha256: Mapped[str] = mapped_column(String(64))
    exported_by: Mapped[str] = mapped_column(String(64), default="")
    exported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


# ---- append-only enforcement for evidence ----
@event.listens_for(Message, "before_update")
def _msg_no_update(mapper, connection, target):  # noqa: ARG001
    raise RuntimeError("Messages are append-only evidence and cannot be modified")


@event.listens_for(Message, "before_delete")
def _msg_no_delete(mapper, connection, target):  # noqa: ARG001
    raise RuntimeError("Messages are append-only evidence and cannot be deleted")


engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)
Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        conv_cols = await conn.run_sync(lambda c: {x["name"] for x in inspect(c).get_columns("conversations")})
        if "delivery_test" not in conv_cols:
            await conn.execute(text("ALTER TABLE conversations ADD COLUMN delivery_test BOOLEAN NOT NULL DEFAULT FALSE"))
        approval_cols = await conn.run_sync(lambda c: {x["name"] for x in inspect(c).get_columns("approvals")})
        if "test_message_id" not in approval_cols:
            await conn.execute(text("ALTER TABLE approvals ADD COLUMN test_message_id INTEGER"))
        if conn.dialect.name == "postgresql":
            types = await conn.run_sync(lambda c: {x["name"]: x["type"] for x in inspect(c).get_columns("messages")})
            if getattr(types["external_msg_id"], "length", None):
                await conn.execute(text("ALTER TABLE messages ALTER COLUMN external_msg_id TYPE TEXT"))
        cols = await conn.run_sync(lambda c: {x["name"] for x in inspect(c).get_columns("cases")})
        if "subject_url" not in cols:  # lightweight migration for databases created before this column existed
            await conn.execute(text("ALTER TABLE cases ADD COLUMN subject_url VARCHAR(512) DEFAULT ''"))
