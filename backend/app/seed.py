import os

from sqlalchemy import select

from . import audit
from .models import PlatformAccount, Session, User
from .security import hash_password

USERS = [
    ("io", "Insp. Karthik R (demo)", "io", "Inspector, Cyber Crime Wing"),
    ("supervisor", "DSP Meenakshi S (demo)", "supervisor", "Deputy Superintendent"),
    ("auditor", "Auditor (demo)", "auditor", "Integrity Auditor"),
    ("admin", "Administrator (demo)", "admin", "System Administrator"),
]
PASSWORD = os.getenv("DEMO_PASSWORD") or "sentinel123"  # set DEMO_PASSWORD on any public deployment

ACCOUNTS = [
    ("telegram", "Telegram Bot (Official Bot API)", "Pending", "Live integration 1. Shows Connected only after a real round trip."),
    ("messenger", "Facebook Messenger (test Page)", "Pending", "Live integration 2. Needs Meta test app credentials."),
    ("webchat", "Web Chat Simulator", "Simulator", "Built-in test channel; not a live platform."),
    ("web", "E-commerce engagement (Playwright)", "Pending", "Works on our own test shops only."),
    ("instagram", "Instagram Direct", "Pending", "Requires a linked professional account and Meta messaging permissions."),
    ("whatsapp", "WhatsApp Business (Cloud API test number)", "Pending", "Live integration 3. Needs Meta WhatsApp test credentials."),
    ("x", "X (Twitter) Direct Messages", "Design only", "Connector designed; access pending. Not claimed as live."),
]


async def seed() -> None:
    async with Session() as s:
        if (await s.execute(select(User).limit(1))).first():
            return
        for username, name, role, rank in USERS:
            s.add(User(username=username, name=name, role=role, rank=rank, password_hash=hash_password(PASSWORD)))
        for platform, label, status, note in ACCOUNTS:
            s.add(PlatformAccount(platform=platform, label=label, status=status, status_note=note))
        await s.flush()
        await audit.log(s, "system", "system.seeded", "", {"users": len(USERS), "accounts": len(ACCOUNTS)})
        await s.commit()
