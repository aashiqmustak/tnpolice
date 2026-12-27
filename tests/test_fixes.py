import pytest
from litestar.exceptions import TooManyRequestsException

from app import ratelimit
from app.connectors.messenger import MessengerConnector
from app.connectors.telegram import TelegramConnector


def test_public_endpoints_are_rate_limited():
    ratelimit._hits.clear()
    for _ in range(ratelimit.LIMIT):
        ratelimit.limit_public(None, None)
    with pytest.raises(TooManyRequestsException):
        ratelimit.limit_public(None, None)
    ratelimit._hits.clear()


def test_attachment_only_messages_are_kept():
    tg = TelegramConnector().receive({"message": {"message_id": 1, "chat": {"id": 5}, "photo": [{"file_id": "s"}, {"file_id": "big"}]}})
    assert tg[0].text == "[attachment]" and tg[0].attachments == ["telegram:photo:big"]
    fb = MessengerConnector().receive({"entry": [{"messaging": [{"sender": {"id": "1234"}, "message": {"mid": "m", "attachments": [{"type": "image", "payload": {"url": "u"}}]}}]}]})
    assert fb[0].attachments == ["messenger:image:u"]


def test_start_command_is_plain_greeting():
    from app.service import _plain
    assert _plain("/start") == "Hi" and _plain("/start ref123") == "Hi" and _plain("Job iruku") == "Job iruku"


def test_login_throttle_locks_after_five_failures():
    from app import ratelimit as r
    k = "someone|1.2.3.4"
    r.login_ok(k)
    for _ in range(4):
        r.login_failed(k)
    assert not r.login_blocked(k)
    r.login_failed(k)
    assert r.login_blocked(k)
    r.login_ok(k)
    assert not r.login_blocked(k)


def test_cors_is_not_wildcard():
    from app.config import settings
    assert "*" not in settings.cors_origins and settings.cors_origins
