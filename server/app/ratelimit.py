"""Global sliding-window limit for the endpoints that are open by design (chat simulator, test shops)."""
import time
from collections import deque

from litestar.exceptions import TooManyRequestsException

LIMIT, WINDOW = 30, 60.0
_hits: deque[float] = deque()


def limit_public(connection, handler) -> None:  # noqa: ARG001  (Litestar guard signature)
    now = time.monotonic()
    while _hits and now - _hits[0] > WINDOW:
        _hits.popleft()
    if len(_hits) >= LIMIT:
        raise TooManyRequestsException("Too many messages. Wait a minute and try again.")
    _hits.append(now)


# ---- login throttle: 5 failures per username+client in 5 minutes -> locked out until the window passes
LOGIN_MAX, LOGIN_WINDOW = 5, 300.0
_fails: dict[str, deque[float]] = {}


def login_blocked(key: str) -> bool:
    q, now = _fails.get(key), time.monotonic()
    while q and now - q[0] > LOGIN_WINDOW:
        q.popleft()
    return bool(q) and len(q) >= LOGIN_MAX


def login_failed(key: str) -> None:
    _fails.setdefault(key, deque()).append(time.monotonic())


def login_ok(key: str) -> None:
    _fails.pop(key, None)
