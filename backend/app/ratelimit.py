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
