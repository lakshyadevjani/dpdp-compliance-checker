"""Single-operator sessions. Local demo is explicitly limited to loopback use."""
import hashlib
import hmac
import re
import secrets
import time
from threading import Lock
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel
from core.config import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])
COOKIE = "dpdp_session"
TTL = 4 * 60 * 60
_sessions = {}
_attempts = {}
_lock = Lock()
_HASH_FORMAT = re.compile(r"[0-9a-f]{32}:[0-9a-f]{128}")


def validate_auth_config():
    if settings.MODE not in ("local", "production"):
        raise RuntimeError("DPDP_MODE must be local or production.")
    if settings.MODE == "production" and (
        not settings.ADMIN_USERNAME or not _HASH_FORMAT.fullmatch(settings.ADMIN_PASSWORD_HASH)
        or not settings.ALLOWED_ORIGINS or "*" in settings.ALLOWED_ORIGINS
        or any(not origin.startswith("https://") for origin in settings.ALLOWED_ORIGINS)
    ):
        raise RuntimeError("Production requires an administrator hash, username and explicit HTTPS origins.")


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ":" + hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("ascii"), n=16384, r=8, p=1, dklen=64).hex()


def verify_password(password, stored):
    if not _HASH_FORMAT.fullmatch(stored) or len(password.encode("utf-8")) > 256:
        return False
    salt, _ = stored.split(":")
    return hmac.compare_digest(password_hash(password, salt), stored)


def check_origin(request):
    origin = request.headers.get("origin")
    if origin and origin not in settings.ALLOWED_ORIGINS:
        raise HTTPException(status_code=403, detail="Origin not allowed.")


def require_operator(request: Request):
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        check_origin(request)
    token = request.cookies.get(COOKIE, "")
    with _lock:
        session = _sessions.get(token)
        if session and session[1] > time.monotonic():
            return session[0]
        _sessions.pop(token, None)
    raise HTTPException(status_code=401, detail="Sign in to continue.")


class LoginInput(BaseModel):
    username: str = ""
    password: str = ""
    demo: bool = False


@router.post("/login")
def login(data: LoginInput, request: Request, response: Response):
    check_origin(request)
    now = time.monotonic()
    ip = request.client.host if request.client else "unknown"
    with _lock:
        for key in list(_attempts):
            if _attempts[key][0] <= now:
                del _attempts[key]
        until, count = _attempts.get(ip, (now + 60, 0))
        if count >= 5 or (ip not in _attempts and len(_attempts) >= 4096):
            raise HTTPException(status_code=429, detail="Too many login attempts. Try again shortly.")
        _attempts[ip] = (until, count + 1)
    if settings.MODE == "local" and data.demo:
        user = {"displayName": "Local demo", "mode": "local"}
    elif settings.MODE == "production" and not data.demo and verify_password(data.password, settings.ADMIN_PASSWORD_HASH) and hmac.compare_digest(data.username.encode(), settings.ADMIN_USERNAME.encode()):
        user = {"displayName": settings.ADMIN_USERNAME, "mode": "production"}
    else:
        raise HTTPException(status_code=401, detail="Invalid credentials or login mode.")
    token = secrets.token_urlsafe(32)
    with _lock:
        _attempts.pop(ip, None)
        for key in list(_sessions):
            if _sessions[key][1] <= now:
                del _sessions[key]
        _sessions.pop(request.cookies.get(COOKIE, ""), None)
        if len(_sessions) >= 128:
            raise HTTPException(status_code=503, detail="Too many active sessions.")
        _sessions[token] = (user, now + TTL)
    response.set_cookie(COOKIE, token, max_age=TTL, httponly=True, secure=settings.MODE == "production", samesite="strict", path="/")
    return user


@router.get("/me")
def me(request: Request):
    return require_operator(request)


@router.get("/mode")
def mode():
    return {"mode": settings.MODE, "url_fetch_enabled": settings.URL_FETCH_ENABLED}


@router.post("/logout")
def logout(request: Request, response: Response):
    check_origin(request)
    with _lock:
        _sessions.pop(request.cookies.get(COOKIE, ""), None)
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=settings.MODE == "production", samesite="strict")
    return {"success": True}
