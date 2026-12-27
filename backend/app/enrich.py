"""Offline enrichment. Every value here is labelled 'enriched', never an observed fact about the suspect."""
import phonenumbers
from phonenumbers import carrier, geocoder

IFSC_BANKS = {
    "SBIN": "State Bank of India", "HDFC": "HDFC Bank", "ICIC": "ICICI Bank", "UTIB": "Axis Bank", "PUNB": "Punjab National Bank",
    "BARB": "Bank of Baroda", "CNRB": "Canara Bank", "IOBA": "Indian Overseas Bank", "KKBK": "Kotak Mahindra Bank", "YESB": "Yes Bank",
    "IDIB": "Indian Bank", "UBIN": "Union Bank of India", "BKID": "Bank of India", "CBIN": "Central Bank of India", "IDFB": "IDFC First Bank",
    "INDB": "IndusInd Bank", "FDRL": "Federal Bank", "KARB": "Karnataka Bank", "TMBL": "Tamilnad Mercantile Bank", "CIUB": "City Union Bank",
    "PYTM": "Paytm Payments Bank", "AIRP": "Airtel Payments Bank", "IPOS": "India Post Payments Bank", "SIBL": "South Indian Bank",
}
UPI_PSPS = {
    "ybl": "PhonePe (Yes Bank)", "ibl": "PhonePe (ICICI Bank)", "axl": "PhonePe (Axis Bank)", "oksbi": "Google Pay (SBI)", "okaxis": "Google Pay (Axis Bank)",
    "okhdfcbank": "Google Pay (HDFC Bank)", "okicici": "Google Pay (ICICI Bank)", "paytm": "Paytm Payments Bank", "ptyes": "Paytm (Yes Bank)",
    "ptsbi": "Paytm (SBI)", "pthdfc": "Paytm (HDFC Bank)", "apl": "Amazon Pay", "upi": "BHIM UPI", "sbi": "State Bank of India", "hdfcbank": "HDFC Bank",
    "icici": "ICICI Bank", "axisbank": "Axis Bank", "ikwik": "MobiKwik", "freecharge": "Freecharge", "airtel": "Airtel Payments Bank", "jio": "Jio Payments Bank",
}


def enrich(kind: str, normalised: str) -> dict:
    try:
        if kind == "phone":
            n = phonenumbers.parse(normalised, "IN")
            return {
                "source": "libphonenumber (offline)",
                "valid": phonenumbers.is_valid_number(n),
                "region": geocoder.description_for_number(n, "en") or "unknown",
                "carrier": carrier.name_for_number(n, "en") or "unknown",
                "note": "Original operator/circle at allocation; number portability can change the current carrier.",
            }
        if kind == "ifsc":
            bank = IFSC_BANKS.get(normalised[:4])
            return {"source": "IFSC prefix table", "bank": bank or "unknown prefix", "branch_code": normalised[5:],
                    "note": "Branch name/district needs the full RBI IFSC dataset (planned)."}
        if kind == "upi":
            handle = normalised.split("@", 1)[1]
            return {"source": "UPI handle table", "psp_or_bank": UPI_PSPS.get(handle, "unknown handle"), "handle": handle}
        if kind in {"domain", "url"}:
            host = normalised.split("/")[0]
            tld = host.rsplit(".", 1)[-1] if "." in host else ""
            flags = []
            if tld in {"xyz", "top", "click", "icu", "vip", "shop", "online", "site", "live", "cfd"}:
                flags.append(f"low-cost TLD .{tld} is common in scam sites")
            if any(b in host for b in ("sbi", "hdfc", "icici", "paytm", "phonepe", "gpay", "amazon", "flipkart", "tnpolice", "cyber")) and host.count(".") >= 1:
                flags.append("contains a well-known brand/agency keyword; check for lookalike")
            if host.replace(".", "").isdigit():
                flags.append("raw IP address")
            return {"source": "heuristic (offline)", "flags": flags, "note": "WHOIS/RDAP age lookup is a planned online enrichment."}
    except Exception as e:  # noqa: BLE001
        return {"source": "error", "error": str(e)}
    return {}
