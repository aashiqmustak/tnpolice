from test_pipeline import client, conv_by_session, setup_case, tok, wait_for  # noqa: F401  (client is a fixture)


async def _revoke_live(client, sup):
    for a in (await client.get("/approvals", headers=sup)).json():
        if a["status"] == "Approved":
            await client.post(f"/approvals/{a['id']}/decision", headers=sup, json={"decision": "revoke"})


async def test_case_has_website_url_field(client):
    io = await tok(client, "io")
    c = (await client.post("/cases", headers=io, json={"complaint_ref": "U-1", "subject_url": "https://fake-shop.example/"})).json()
    assert c["subject_url"] == "https://fake-shop.example/"
    assert (await client.get(f"/cases/{c['id']}", headers=io)).json()["subject_url"] == "https://fake-shop.example/"


async def test_integration_status_uses_statement_wording(client):
    io = await tok(client, "io")
    by = {a["platform"]: a for a in (await client.get("/accounts", headers=io)).json()}
    assert by["instagram"]["integration_status"] == "Restricted" and "Not claimed as live" in by["instagram"]["note"]
    assert by["messenger"]["integration_status"] in {"Pending Approval", "Connected"}
    assert by["webchat"]["integration_status"] == "Simulator"


async def test_profile_and_agent_trace(client):
    sup = await tok(client, "supervisor")
    await _revoke_live(client, sup)
    io, sup, case = await setup_case(client, "pr")
    await client.post("/sim/message", json={"session": "pr1", "text": "I am Rahul from Pune. Pay to rahul.q@oksbi, call 98400 12345"})
    cv = await wait_for(lambda: conv_by_session(client, io, "pr1"))
    assert cv
    async def ready():
        d = await conv_by_session(client, io, "pr1")
        return d if d and any(m["direction"] == "out" for m in d["messages"]) else None
    d = await wait_for(ready)
    cid = d["conversation"]["id"]

    p = (await client.get(f"/conversations/{cid}/profile", headers=io)).json()
    assert any(i["value"] == "rahul.q@oksbi" for i in p["groups"]["financial"])
    assert all(i["message_id"] and len(i["source_sha256"]) == 64 for g in p["groups"].values() for i in g)  # every item links to its source
    assert "does not identify an individual" in p["disclaimer"]
    assert p["verification"].startswith("Unverified")

    t = (await client.get(f"/conversations/{cid}/trace", headers=io)).json()
    agents = {s["agent"] for s in t["steps"]}
    assert {"Information Extraction Agent", "Conversation Agent", "Policy Guard", "Profiling and Reporting Agent"} <= agents
    assert any(s["handoff_to"] for s in t["steps"])

    lst = (await client.get("/profiles", headers=io)).json()
    assert any(x["conversation_id"] == cid for x in lst)


async def test_report_contains_profiles_section(client):
    sup = await tok(client, "supervisor")
    await _revoke_live(client, sup)
    io, sup, case = await setup_case(client, "rp")
    await client.post("/sim/message", json={"session": "rp1", "text": "send fee to rp.z@oksbi"})
    await wait_for(lambda: conv_by_session(client, io, "rp1"))
    import asyncio; await asyncio.sleep(2)
    r = await client.post(f"/cases/{case['id']}/export?format=html", headers=io)
    assert r.status_code == 201
    body = (await client.get(f"/exports/{r.json()['id']}/download", headers=io)).text
    assert "Suspect account profiles" in body and "rp.z@oksbi" in body
