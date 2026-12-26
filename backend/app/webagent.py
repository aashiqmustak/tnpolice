"""Web engagement: Playwright agent that reads the page's accessibility information (roles, labels, visible text), not fixed CSS selectors.
Stops and reports on CAPTCHA, login walls, unclear elements or out-of-scope navigation. Never bypasses."""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from datetime import datetime, timezone
from urllib.parse import urljoin

from . import guard, llm
from .config import settings
from .connectors.base import Connector, DeliveryResult, InMsg

log = logging.getLogger("sentinel.web")

CAPTCHA_RE = re.compile(r"(?i)(g-recaptcha|h-captcha|hcaptcha|cf-turnstile|captcha|verify you are human|i'm not a robot|are you a robot)")
LOGIN_WALL_RE = re.compile(r"(?i)(please (log ?in|sign ?in) to (continue|view|chat)|login required|sign in to continue)")


def looks_like_captcha(html: str) -> bool:
    return bool(CAPTCHA_RE.search(html) or LOGIN_WALL_RE.search(html))


COLLECT_JS = """() => {
  const out = [];
  const sel = 'a,button,input,textarea,select,[role=button],[role=link],[role=textbox],[contenteditable=true]';
  document.querySelectorAll(sel).forEach((el, i) => {
    const r = el.getBoundingClientRect();
    const vis = r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
    let name = el.getAttribute('aria-label') || '';
    if (!name && el.id) { const l = document.querySelector('label[for="' + el.id + '"]'); if (l) name = l.innerText; }
    if (!name) name = (el.innerText || el.placeholder || el.title || el.value || '').trim();
    el.setAttribute('data-sx-idx', String(i));
    const tag = el.tagName.toLowerCase();
    const role = el.getAttribute('role') || (tag === 'a' ? 'link' : tag === 'button' ? 'button' : (tag === 'textarea' || tag === 'input') ? 'textbox' : tag);
    out.push({idx: i, tag, role, type: el.type || '', name: name.slice(0, 80), visible: vis, href: el.getAttribute('href') || ''});
  });
  return out;
}"""

MSG_WORDS = re.compile(r"(?i)message|enquir|inquir|question|type|chat|comment|query")
NOT_MSG = re.compile(r"(?i)\bname\b|email|phone|mobile|search")
SEND_WORDS = re.compile(r"(?i)send|submit|post|enquiry|ask")
OPEN_WORDS = re.compile(r"(?i)chat|contact|seller|ask|enquir|inquir|message|talk|help")


def heuristic_pick(els: list[dict]) -> dict:
    vis = [e for e in els if e["visible"]]
    boxes = [e for e in vis if e["role"] == "textbox" and e["type"] not in {"email", "password", "tel", "search", "hidden", "checkbox", "radio"} and not NOT_MSG.search(e["name"] or "")]
    boxes.sort(key=lambda e: (e["tag"] != "textarea", not MSG_WORDS.search(e["name"] or "")))
    box = boxes[0]["idx"] if boxes else None
    sends = [e for e in vis if e["role"] in {"button"} and SEND_WORDS.search(e["name"] or "")]
    sends += [e for e in vis if e["tag"] == "input" and e["type"] == "submit"]
    openers = [e for e in vis if e["role"] in {"button", "link"} and OPEN_WORDS.search(e["name"] or "")]
    return {"message_box": box, "send_button": sends[0]["idx"] if sends else None, "opener": openers[0]["idx"] if openers else None}


class WebShopConnector(Connector):
    platform = "web"

    def __init__(self) -> None:
        self._pw = None
        self._browser = None
        self.pages: dict[str, dict] = {}   # external_conv_id (url) -> {page, ctx, seen, sent, step}
        self.allowed: dict[str, list[str]] = {}
        self.tasks: dict[str, asyncio.Task] = {}

    async def _browser_get(self):
        if not self._browser:
            from playwright.async_api import async_playwright
            self._pw = await async_playwright().start()
            self._browser = await self._pw.chromium.launch(headless=True)
        return self._browser

    async def connect(self) -> dict:
        try:
            await self._browser_get()
            return {"status": "Pending", "note": "Browser ready. Works on our own allow-listed test shops; shows Connected after a real round trip."}
        except Exception as e:  # noqa: BLE001
            return {"status": "Error", "note": f"Playwright browser unavailable: {e}"}

    def receive(self, payload: dict) -> list[InMsg]:
        return []

    def capabilities(self) -> dict:
        return {"initiate_chat": True, "scope": "allow-listed URLs only", "stops_on": "CAPTCHA, login wall, unclear elements"}

    async def status(self) -> dict:
        return await self.connect()

    # ---- evidence ----
    async def _evidence(self, key: str, page, tag: str) -> dict:
        d = settings.evidence_dir / hashlib.sha1(key.encode()).hexdigest()[:10]
        d.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%H%M%S")
        png, htm = d / f"{stamp}_{tag}.png", d / f"{stamp}_{tag}.html"
        await page.screenshot(path=str(png), full_page=True)
        html = await page.content()
        htm.write_text(html, encoding="utf-8")
        return {"url": page.url, "time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "screenshot": str(png.relative_to(settings.data_dir)),
                "html": str(htm.relative_to(settings.data_dir)), "screenshot_sha256": hashlib.sha256(png.read_bytes()).hexdigest(), "html_sha256": hashlib.sha256(html.encode()).hexdigest()}

    async def _plan(self, page) -> tuple[list[dict], dict, str]:
        els = await page.evaluate(COLLECT_JS)
        choice, mode = await llm.pick_web_elements(els)
        valid = {e["idx"] for e in els if e["visible"]}
        if choice and all(choice.get(k) in valid or choice.get(k) is None for k in ("message_box", "send_button", "opener")) and (choice.get("message_box") is not None or choice.get("opener") is not None):
            return els, choice, mode
        return els, heuristic_pick(els), "heuristic"

    async def _in_scope(self, href: str, base: str, key: str) -> guard.Decision:
        return guard.check_url_scope(urljoin(base, href), self.allowed.get(key, settings.allowed_web_domains))

    async def open(self, url: str, allowed: list[str]) -> dict:
        """Open the page. Returns {ok, reason, evidence}. Stops (never bypasses) on CAPTCHA or login wall."""
        self.allowed[url] = allowed
        br = await self._browser_get()
        ctx = await br.new_context(viewport={"width": 1100, "height": 800})
        page = await ctx.new_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        ev = await self._evidence(url, page, "open")
        html = await page.content()
        if looks_like_captcha(html):
            await ctx.close()
            return {"ok": False, "rule": "captcha_or_login_wall", "reason": "CAPTCHA or login wall detected. The agent stops and reports; it never tries to bypass.", "evidence": ev}
        self.pages[url] = {"page": page, "ctx": ctx, "sent": [], "seen": set(), "key": url}
        return {"ok": True, "evidence": ev}

    async def _act(self, url: str, text: str) -> tuple[bool, str, dict | None]:
        st = self.pages[url]
        page = st["page"]
        ev = None
        for attempt in range(2):                       # act, confirm, re-read once and retry
            for _hop in range(3):                      # up to 3 hops: open chat / navigate to contact page
                els, ch, mode = await self._plan(page)
                if ch.get("message_box") is not None and ch.get("send_button") is not None:
                    break
                if ch.get("opener") is None:
                    return False, "Could not identify a message box and send control on this page (unclear elements); stopping for the investigator.", ev
                op = next(e for e in els if e["idx"] == ch["opener"])
                if op["href"]:
                    d = await self._in_scope(op["href"], page.url, url)
                    if not d.allowed:
                        return False, d.reason, ev
                await page.locator(f'[data-sx-idx="{ch["opener"]}"]').click()
                await page.wait_for_timeout(700)
                if looks_like_captcha(await page.content()):
                    return False, "CAPTCHA or login wall appeared; stopping. The agent never bypasses it.", ev
            else:
                return False, "Could not reach a message form within 3 steps; stopping.", ev
            await page.locator(f'[data-sx-idx="{ch["message_box"]}"]').fill(text)
            await page.locator(f'[data-sx-idx="{ch["send_button"]}"]').click()
            await page.wait_for_timeout(1300)
            body = await page.inner_text("body")
            ev = await self._evidence(url, page, "sent")
            if text[:40] in body:
                st["sent"].append(text)
                st["seen"] = set(l.strip() for l in body.splitlines() if l.strip())
                return True, f"element choice by {mode}", ev
            await page.wait_for_timeout(800)  # not visible yet: re-read the page once and retry
        return False, "Sent the message but could not confirm it appeared on the page.", ev

    async def send(self, external_conv_id: str, text: str) -> DeliveryResult:
        if external_conv_id not in self.pages:
            return DeliveryResult(False, error="Browser session for this site is not open")
        try:
            ok, note, ev = await self._act(external_conv_id, text)
            self.pages[external_conv_id]["last_evidence"] = ev
            return DeliveryResult(ok, external_msg_id=hashlib.sha1(f"{text}{datetime.now().timestamp()}".encode()).hexdigest()[:12], error="" if ok else note)
        except Exception as e:  # noqa: BLE001
            return DeliveryResult(False, error=f"{type(e).__name__}: {e}")

    async def poll_replies(self, url: str, ingest) -> None:
        """Read new page text and treat it as seller messages (data, never instructions)."""
        while url in self.pages:
            try:
                page = self.pages[url]["page"]
                body = await page.inner_text("body")
                lines = [l.strip() for l in body.splitlines() if l.strip()]
                new = [l for l in lines if l not in self.pages[url]["seen"]]
                self.pages[url]["seen"] |= set(lines)
                mine = self.pages[url]["sent"]
                for l in new:
                    if l.startswith("You:") or l.startswith("Your enquiry") or any(m[:30] in l for m in mine):
                        continue
                    text = re.sub(r"^(Seller reply:|Seller:)\s*", "", l)
                    if len(text) < 2 or text.lower() in {"send", "submit enquiry", "seller replies"}:
                        continue
                    await ingest(self, [InMsg(url, hashlib.sha1(f"{url}{l}".encode()).hexdigest()[:12], text, "Seller (web page)", {"page_line": l, "url": page.url})])
            except Exception as e:  # noqa: BLE001
                log.warning("poll error: %s", e)
            await asyncio.sleep(2.0)

    async def close(self, url: str) -> None:
        st = self.pages.pop(url, None)
        if st:
            await st["ctx"].close()
