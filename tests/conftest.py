import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DEMO_PASSWORD"] = "sentinel123"
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{_tmp}/test.db"
os.environ["LLM_MODE"] = "mock"
os.environ["LLM_API_KEY"] = ""
os.environ["TELEGRAM_BOT_TOKEN"] = ""

if os.getenv("TEST_DATABASE_URL"):  # pytest uses one event loop per test; asyncpg connections cannot be pooled across them
    import sqlalchemy.ext.asyncio as _sa
    from sqlalchemy.pool import NullPool

    _make = _sa.create_async_engine
    _sa.create_async_engine = lambda url, **kw: _make(url, **{**kw, "poolclass": NullPool})


import asyncio

import pytest


@pytest.fixture(autouse=True)
def _fresh_process_lock():
    """pytest gives every test its own event loop; the module-level lock must not stay bound to an earlier one."""
    from app import service
    service._process_lock = asyncio.Lock()
    yield
