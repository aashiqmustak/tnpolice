"""Load a SYNTHETIC demo dataset through the public API (dummy data only; clearly fictional).
Usage: uv run python scripts/seed_demo.py   (backend must be running on :8000)"""
import os
import time

import httpx

B = "http://localhost:8000"
c = httpx.Client(base_url=B, timeout=60)


def login(u):
    return {"Authorization": "Bearer " + c.post("/auth/login", json={"username": u, "password": os.getenv("DEMO_PASSWORD") or "sentinel123"}).json()["token"]}


io, sup = login("io"), login("supervisor")
if c.get("/cases", headers=io).json():
    raise SystemExit("Cases already exist; delete data/sentinel.db and restart the backend for a clean demo dataset.")
acct = {a["platform"]: a for a in c.get("/accounts", headers=io).json()}["webchat"]

CASES = [
    ("CR 214/2026", "investment or trading", "Chennai", "Synthetic: complainant says a 'trading coach' promised 40% weekly returns.",
     "demo-inv", ["Hello sir, I am Arjun Mehta from Pune. Join our crypto trading plan, 40% profit weekly.",
                  "Minimum deposit 5000. Pay to fastprofit.arjun@oksbi and send screenshot.",
                  "Call my manager 98400 12345. Site: https://fast-profit-trade.xyz/join"]),
    ("CR 231/2026", "fake job", "Coimbatore", "Synthetic: work-from-home job with a registration fee.",
     "demo-job", ["Hi I am Arjun, I am in Chennai. Work from home job, salary 30000 per month.",
                  "Registration fee 999, pay to fastprofit.arjun@oksbi. Join telegram @arjun_hr_jobs",
                  "Mail documents to hr.desk@jobs-india.online"]),
]
for ref, cat, dist, bg, session, lines in CASES:
    case = c.post("/cases", headers=io, json={"complaint_ref": ref, "category": cat, "district": dist, "background": bg}).json()
    ap = c.post(f"/cases/{case['id']}/approvals", headers=io, json={"account_id": acct["id"], "message_limit": 30, "expires_in_hours": 48}).json()
    c.post(f"/approvals/{ap['id']}/decision", headers=sup, json={"decision": "approve"})
    time.sleep(1)
    for line in lines:
        c.post("/sim/message", json={"session": session, "text": line, "name": "Synthetic suspect"})
        time.sleep(2.5)
    print("seeded", case["reference"])
print("Done. Open the dashboard; the same UPI ID appears as an exact cross-conversation match.")
