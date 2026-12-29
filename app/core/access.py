"""Optional single-user access control for a loopback PageTrace instance.

No browser-readable API secret is persisted. A signed, short-lived cookie or
explicit bearer token authorizes requests. This is not tenant isolation.
"""
from dataclasses import dataclass
import hashlib
import hmac
import os
import secrets
import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from starlette.requests import Request as StarletteRequest
from starlette.responses import JSONResponse

COOKIE = "pagetrace_session"
SESSION_SECONDS = 8 * 60 * 60


@dataclass
class AccessPolicy:
    token: str = ""
    secure_cookie: bool = False

    @classmethod
    def from_environment(cls):
        token = os.getenv("PAGETRACE_ACCESS_TOKEN", "")
        if token and (len(token.encode("utf-8")) < 32 or len(token) > 512):
            raise ValueError("PAGETRACE_ACCESS_TOKEN must contain at least 32 bytes and at most 512 characters")
        return cls(token, os.getenv("PAGETRACE_SECURE_COOKIE", "").lower() in ("true", "1"))

    @property
    def enabled(self):
        return bool(self.token)

    def matches(self, value: str):
        return self.enabled and hmac.compare_digest(value.encode(), self.token.encode())

    def sign(self, payload):
        return hmac.new(self.token.encode(), ("session:" + payload).encode(), hashlib.sha256).hexdigest()

    def issue(self):
        payload = f"{int(time.time()) + SESSION_SECONDS}.{secrets.token_hex(16)}"
        return payload + "." + self.sign(payload)

    def authenticated(self, request):
        if not self.enabled:
            return True
        bearer = request.headers.get("authorization", "")
        if bearer.startswith("Bearer ") and self.matches(bearer[7:]):
            return True
        value = request.cookies.get(COOKIE, "")
        try:
            expiration, nonce, signature = value.split(".")
            return (int(expiration) > time.time() and len(nonce) == 32
                    and hmac.compare_digest(signature.encode(), self.sign(expiration + "." + nonce).encode()))
        except (ValueError, TypeError):
            return False


class AccessGuard:
    def __init__(self, app, policy):
        self.app, self.policy = app, policy

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] != "OPTIONS" and scope["path"].rstrip("/") not in ("", "/session"):
            if not self.policy.authenticated(StarletteRequest(scope)):
                return await JSONResponse({"detail": "Sign in to access PageTrace."}, 401,
                                          headers={"Cache-Control": "no-store"})(scope, receive, send)
        return await self.app(scope, receive, send)


class Login(BaseModel):
    token: str = Field(min_length=1, max_length=512)


def session_router(policy):
    router = APIRouter()

    @router.get("/session/")
    def status(request: Request):
        return {"required": policy.enabled, "authenticated": policy.authenticated(request)}

    @router.post("/session/")
    def sign_in(payload: Login, response: Response):
        if not policy.enabled or not policy.matches(payload.token):
            raise HTTPException(401, "Invalid access token.")
        response.set_cookie(COOKIE, policy.issue(), max_age=SESSION_SECONDS, httponly=True,
                            secure=policy.secure_cookie, samesite="strict", path="/")
        return {"authenticated": True}

    @router.delete("/session/")
    def sign_out(response: Response):
        response.delete_cookie(COOKIE, path="/", httponly=True,
                               secure=policy.secure_cookie, samesite="strict")
        return {"authenticated": False}

    return router
