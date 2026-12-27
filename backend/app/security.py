import hashlib
import hmac
import os
import time

import jwt
from litestar.connection import ASGIConnection
from litestar.exceptions import NotAuthorizedException, PermissionDeniedException
from litestar.handlers.base import BaseRouteHandler

from .config import settings

ROLES = ("io", "supervisor", "auditor", "admin")


def hash_password(pw: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 120_000)
    return salt.hex() + "$" + h.hex()


def check_password(pw: str, stored: str) -> bool:
    salt_hex, h = stored.split("$")
    return hmac.compare_digest(hash_password(pw, bytes.fromhex(salt_hex)).split("$")[1], h)


def make_token(user) -> str:
    payload = {"sub": user.username, "uid": user.id, "role": user.role, "name": user.name, "exp": int(time.time()) + 12 * 3600}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as e:
        raise NotAuthorizedException("Invalid or expired token") from e


def current_user(connection: ASGIConnection) -> dict:
    auth = connection.headers.get("authorization", "")
    token = auth[7:] if auth.lower().startswith("bearer ") else connection.query_params.get("token", "")
    if not token:
        raise NotAuthorizedException("Login required")
    return decode_token(token)


def require(*roles: str):
    """Route guard factory: require(\"supervisor\", \"admin\")."""
    def _guard(connection: ASGIConnection, _: BaseRouteHandler) -> None:
        user = current_user(connection)
        if roles and user["role"] not in roles:
            raise PermissionDeniedException(f"Role '{user['role']}' cannot do this")
    return _guard


def authenticated(connection: ASGIConnection, _: BaseRouteHandler) -> None:
    current_user(connection)
