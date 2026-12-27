import json
from unittest.mock import AsyncMock

import httpx
import pytest

from app import service
from app.config import settings
from app.connectors.instagram import InstagramConnector
from test_pipeline import client  # noqa: F401
from test_whatsapp import sign


@pytest.fixture
def ig(monkeypatch):
    for key, value in {"instagram_account_id": "123", "meta_app_secret": "test",
                       "meta_page_token": "page", "meta_verify_token": "verify"}.items():
        monkeypatch.setattr(settings, key, value)
    return InstagramConnector()


def payload(**fields):
    event = {"sender": {"id": "456"}, "recipient": {"id": "123"},
             "message": {"mid": "mid.1", **fields}}
    return {"object": "instagram", "entry": [{"id": "123", "messaging": [event]}]}


async def test_signed_instagram_route(client, ig, monkeypatch):
    ingest = AsyncMock()
    monkeypatch.setattr(service, "ingest", ingest)
    raw = json.dumps(payload(text="hello")).encode()
    assert (await client.post("/webhooks/meta", content=raw)).status_code == 403
    ingest.assert_not_called()
    assert (await client.post("/webhooks/meta", content=raw, headers=sign(raw))).status_code == 200
    connector, messages = ingest.call_args.args
    assert connector.platform == "instagram"
    assert [(m.external_conv_id, m.text) for m in messages] == [("456", "hello")]


def test_instagram_filters(ig, monkeypatch):
    assert not ig.receive(payload(text="hi", is_echo=True))
    assert not ig.receive(payload(text="hi", is_deleted=True))
    assert not ig.receive(payload())
    data = payload(attachments=[{"type": "image"}])
    assert ig.receive(data)[0].attachments == ["instagram:image:mid.1"]
    data["entry"][0]["id"] = "999"
    assert not ig.receive(data)
    monkeypatch.setattr(settings, "instagram_account_id", "")
    assert not ig.receive(payload(text="hello"))


@pytest.mark.parametrize("code,body,ok", [(200, {"message_id": "out1"}, True), (200, {}, False), (403, {}, False)])
async def test_instagram_delivery(ig, monkeypatch, code, body, ok):
    async def respond(self, request, **kwargs):
        assert request.url.path.endswith("/me/messages")
        assert request.headers["authorization"] == "Bearer page"
        assert json.loads(request.content) == {"recipient": {"id": "456"}, "message": {"text": "hello"}}
        return httpx.Response(code, json=body, request=request)
    monkeypatch.setattr(httpx.AsyncClient, "send", respond)
    result = await ig.send("456", "hello")
    assert result.ok is ok
    assert result.external_msg_id == body.get("message_id", "")


@pytest.mark.parametrize("account_id,expected", [("123", "Pending"), ("456", "Error")])
async def test_account_check_uses_authorized_instagram_object(ig, monkeypatch, account_id, expected):
    async def respond(self, request, **kwargs):
        assert request.url.path.endswith("/123")
        assert request.url.params["fields"] == "id,username"
        return httpx.Response(200, json={"id": account_id, "username": "demo"}, request=request)
    monkeypatch.setattr(httpx.AsyncClient, "send", respond)
    assert (await ig.connect())["status"] == expected
