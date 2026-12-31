"""Security middleware shared by ASTRA's HTTP application."""
from starlette.responses import JSONResponse

MAX_REQUEST_BYTES = 64 * 1024


class RequestSizeLimitMiddleware:
    """Reject oversized HTTP request bodies before route handlers parse them."""

    def __init__(self, app, max_bytes: int = MAX_REQUEST_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        raw_length = headers.get(b"content-length")
        if raw_length:
            try:
                if int(raw_length) > self.max_bytes:
                    response = JSONResponse(
                        {"detail": "Request body is too large."}, status_code=413
                    )
                    await response(scope, receive, send)
                    return
            except ValueError:
                response = JSONResponse(
                    {"detail": "Invalid Content-Length header."}, status_code=400
                )
                await response(scope, receive, send)
                return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _RequestTooLarge
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _RequestTooLarge:
            response = JSONResponse(
                {"detail": "Request body is too large."}, status_code=413
            )
            await response(scope, receive, send)


class _RequestTooLarge(Exception):
    pass


class SecurityHeadersMiddleware:
    """Apply browser security headers consistently to API and static responses."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_security_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {key.lower() for key, _ in headers}
                security_headers = {
                    b"x-content-type-options": b"nosniff",
                    b"x-frame-options": b"DENY",
                    b"referrer-policy": b"strict-origin-when-cross-origin",
                    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
                    b"cross-origin-opener-policy": b"same-origin",
                    b"content-security-policy": (
                        b"default-src 'self'; base-uri 'self'; object-src 'none'; "
                        b"frame-ancestors 'none'; form-action 'self'; "
                        b"script-src 'self' https://cdn.jsdelivr.net; "
                        b"style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                        b"font-src 'self' https://fonts.gstatic.com data:; "
                        b"img-src 'self' https: data: blob:; connect-src 'self' https:; "
                        b"upgrade-insecure-requests"
                    ),
                    b"strict-transport-security": b"max-age=31536000; includeSubDomains",
                }
                if scope.get("path", "").startswith(("/auth/", "/account/")):
                    security_headers[b"cache-control"] = b"no-store"
                for key, value in security_headers.items():
                    if key not in existing:
                        headers.append((key, value))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_security_headers)
