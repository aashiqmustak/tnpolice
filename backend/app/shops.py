"""Our own test e-commerce sites (two differently built shops + a CAPTCHA page) and a seller screen. In-memory, for demos only."""
from __future__ import annotations

import itertools
from pathlib import Path

from litestar import Response, get, post
from litestar.exceptions import NotFoundException

from .config import ROOT
from .ratelimit import limit_public

SITES = ROOT / "testsites"
_ids = itertools.count(1)
STORE: dict[str, dict[str, list[dict]]] = {"a": {}, "b": {}}


def _page(path: Path) -> Response:
    if not path.exists():
        raise NotFoundException()
    return Response(path.read_text(encoding="utf-8"), media_type="text/html")


@get(["/shops/a", "/shops/a/"], sync_to_thread=False)
def shop_a() -> Response:
    return _page(SITES / "shop_a" / "index.html")


@get(["/shops/b", "/shops/b/"], sync_to_thread=False)
def shop_b() -> Response:
    return _page(SITES / "shop_b" / "index.html")


@get("/shops/b/contact.html", sync_to_thread=False)
def shop_b_contact() -> Response:
    return _page(SITES / "shop_b" / "contact.html")


@get(["/shops/c", "/shops/c/"], sync_to_thread=False)
def shop_c() -> Response:
    return _page(SITES / "shop_c_captcha.html")


@get("/shops/{shop:str}/seller", sync_to_thread=False)
def seller_screen(shop: str) -> Response:
    return _page(SITES / "seller.html")


@post("/shops/{shop:str}/api/message", status_code=200, sync_to_thread=False, guards=[limit_public])
def shop_post(shop: str, data: dict) -> dict:
    if shop not in STORE:
        raise NotFoundException()
    m = {"id": next(_ids), "from": "seller" if data.get("from") == "seller" else "buyer", "text": str(data.get("text", ""))[:2000]}
    STORE[shop].setdefault(str(data.get("sid", "x")), []).append(m)
    return m


@get("/shops/{shop:str}/api/messages", sync_to_thread=False)
def shop_msgs(shop: str, sid: str, after: int = 0) -> list[dict]:
    return [m for m in STORE.get(shop, {}).get(sid, []) if m["id"] > after]


@get("/shops/{shop:str}/api/all", sync_to_thread=False)
def shop_all(shop: str) -> dict:
    return STORE.get(shop, {})


HANDLERS = [shop_a, shop_b, shop_b_contact, shop_c, seller_screen, shop_post, shop_msgs, shop_all]
