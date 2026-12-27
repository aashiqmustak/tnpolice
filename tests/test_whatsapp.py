import hashlib
import hmac
import json

from app.config import settings
from app.connectors.whatsapp import WhatsAppConnector

from test_pipeline import client  # noqa: F401

WA = {"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
    "contacts": [{"wa_id": "919876543210", "profile": {"name": "Raj"}}],
    "messages": [{"from": "919876543210", "id": "wamid.1", "type": "text", "text": {"body": "pay to raj.k@oksbi"}},
                 {"from": "919876543210", "id": "wamid.2", "type": "image", "image": {"id": "MEDIA1"}}]}}]}]}


def sign(raw: bytes) -> dict:
    return {"x-hub-signature-256": "sha256=" + hmac.new(settings.meta_app_secret.encode(), raw, hashlib.sha256).hexdigest(), "content-type": "application/json"}


def test_receive_parses_text_and_attachment():
    out = WhatsAppConnector().receive(WA)
    assert [m.text for m in out] == ["pay to raj.k@oksbi", "[attachment]"]
    assert out[0].external_conv_id == "919876543210" and out[0].display_name == "Raj"
    assert out[1].attachments == ["whatsapp:image:MEDIA1"]


def test_status_updates_ignored():
    assert WhatsAppConnector().receive({"entry": [{"changes": [{"value": {"statuses": [{"id": "x"}]}}]}]}) == []


async def test_meta_webhook_verify_and_signature(client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "meta_app_secret", "s3cret")
    monkeypatch.setattr(settings, "meta_verify_token", "vt")
    ok = await client.get("/webhooks/meta", params={"hub.mode": "subscribe", "hub.verify_token": "vt", "hub.challenge": "123"})
    assert ok.status_code == 200 and ok.text == "123"
    assert (await client.get("/webhooks/meta", params={"hub.mode": "subscribe", "hub.verify_token": "bad", "hub.challenge": "1"})).status_code == 403
    raw = json.dumps(WA).encode()
    assert (await client.post("/webhooks/meta", content=raw, headers={"x-hub-signature-256": "sha256=00"})).status_code == 403
    assert (await client.post("/webhooks/meta", content=raw, headers=sign(raw))).status_code == 200
    legacy = await client.post("/webhooks/messenger", content=raw, headers=sign(raw))
    assert legacy.status_code == 200


async def test_whatsapp_is_a_real_platform_not_design_only(client):  # noqa: F811
    r = await client.post("/auth/login", json={"username": "io", "password": "sentinel123"})
    accts = (await client.get("/accounts", headers={"Authorization": "Bearer " + r.json()["token"]})).json()
    wa = next(a for a in accts if a["platform"] == "whatsapp")
    assert wa["integration_status"] in {"Pending Approval", "Connected"}
