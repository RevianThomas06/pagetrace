"""Local-first HTTP guardrails; not a substitute for deployment authentication."""
from collections import deque
from time import monotonic
from starlette.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.trustedhost import TrustedHostMiddleware

LOCAL_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]", "::1")
CHAT_LIMIT = 512 * 1024
UPLOAD_LIMIT = 21 * 1024 * 1024  # PDF limit plus multipart overhead


class LocalRequestGuard:
    """Reject foreign browser origins and bound request bodies before parsing."""
    def __init__(self, app, origins=LOCAL_ORIGINS):
        self.app = app
        self.origins = set(origins)
        self.requests = {}
        self.limits = {"/chat": 12, "/general-chat": 12, "/upload-pdf": 6, "/session": 5}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        method = scope["method"]
        if origin and origin not in self.origins:
            return await JSONResponse({"detail": "Origin not allowed."}, 403)(scope, receive, send)
        if method in ("POST", "PUT", "PATCH", "DELETE"):
            route = scope["path"].rstrip("/")
            limit_per_minute = self.limits.get(route) if method == "POST" else None
            if limit_per_minute:
                now = monotonic()
                # Shared local instance; limit is keyed by endpoint, rather than
                # trusting spoofable forwarded client-IP headers.
                events = self.requests.setdefault(route, deque())
                while events and now - events[0] >= 60:
                    events.popleft()
                if len(events) >= limit_per_minute:
                    return await JSONResponse({"detail": "Too many requests; try again shortly."}, 429,
                                              headers={"Retry-After": str(max(1, int(60 - (now - events[0])) + 1))})(scope, receive, send)
                events.append(now)
            if headers.get("sec-fetch-site") == "cross-site" and origin not in self.origins:
                return await JSONResponse({"detail": "Cross-site request rejected."}, 403)(scope, receive, send)
            limit = UPLOAD_LIMIT if scope["path"].rstrip("/") == "/upload-pdf" else CHAT_LIMIT
            try:
                declared = int(headers.get("content-length", "0"))
                if declared < 0:
                    raise ValueError()
            except ValueError:
                return await JSONResponse({"detail": "Invalid content length."}, 400)(scope, receive, send)
            if declared > limit:
                return await JSONResponse({"detail": "Request exceeds the size limit."}, 413)(scope, receive, send)
            # Buffer only bounded bodies, including requests without Content-Length.
            chunks = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                body = message.get("body", b"")
                if len(chunks) + len(body) > limit:
                    return await JSONResponse({"detail": "Request exceeds the size limit."}, 413)(scope, receive, send)
                chunks.extend(body)
                if not message.get("more_body", False):
                    break
            payload = bytes(chunks)
            del chunks
            original_receive = receive
            sent = False

            async def bounded_receive():
                nonlocal sent
                if not sent:
                    sent = True
                    return {"type": "http.request", "body": payload, "more_body": False}
                return await original_receive()
            receive = bounded_receive

        async def protected_send(message):
            if message["type"] == "http.response.start":
                response = MutableHeaders(scope=message)
                response.setdefault("X-Content-Type-Options", "nosniff")
                response.setdefault("Cache-Control", "no-store")
                response.setdefault("Referrer-Policy", "no-referrer")
            await send(message)
        return await self.app(scope, receive, protected_send)


def add_local_guards(app):
    app.add_middleware(LocalRequestGuard)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(LOCAL_HOSTS))
