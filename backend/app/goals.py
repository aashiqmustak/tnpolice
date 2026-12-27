"""Intelligence goal tracker: which investigative targets a conversation has already produced, and which are still missing."""
from __future__ import annotations

GOALS = [
    # key, label, indicator types that satisfy it, natural question used to steer the agent
    ("payment_destination", "Payment destination (UPI / bank account / wallet)", {"upi", "bank_account", "wallet"}, "where exactly the money should be sent"),
    ("contact", "Contact (phone / email / handle)", {"phone", "email", "handle"}, "a number or handle to reach them on if the chat fails"),
    ("website", "Website or link", {"url", "domain"}, "which website or page this is run from"),
    ("account_holder", "Name of the person or business", {"name", "alias", "organisation"}, "the name of the person or company they represent"),
    ("location", "Claimed location", {"location"}, "where they or the company are based"),
]


def compute(indicators: list) -> dict:
    """indicators: rows with .type, .value, .label. Returns the tracker state."""
    by_type: dict[str, list] = {}
    for i in indicators:
        by_type.setdefault(i.type, []).append(i)
    items = []
    for key, label, types, _ in GOALS:
        hits = [i for t in types for i in by_type.get(t, [])]
        items.append({"key": key, "label": label, "collected": bool(hits), "values": sorted({i.value for i in hits})[:4],
                      "verified_by_observation": any(i.label == "observed" for i in hits)})
    notes = []
    if by_type.get("bank_account") and not by_type.get("ifsc"):
        notes.append("Bank account collected without an IFSC code; ask which bank or branch.")
    done = sum(1 for i in items if i["collected"])
    missing = [i["key"] for i in items if not i["collected"]]
    return {"items": items, "collected": done, "total": len(items), "completeness": round(100 * done / len(items)),
            "missing": missing, "next_targets": [g[3] for g in GOALS if g[0] in missing], "notes": notes}
