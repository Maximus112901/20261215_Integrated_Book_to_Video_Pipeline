"""Keeps other websites from driving the local app (ADR 0010).

The server listens on 127.0.0.1 only, but the owner's browser can reach it, so a page on any
site could POST a form to it and write to the append-only provenance log. State-changing
requests therefore must come from this app's own pages. Follows OWASP's CSRF cheat sheet:
Fetch Metadata first, then the Origin check as a fallback; a missing header proves nothing.
"""

from collections.abc import Mapping
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

LOCAL_HOSTS = ["127.0.0.1", "localhost"]
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _origin_of(url: str) -> str | None:
    parts = urlsplit(url)
    if not parts.scheme or not parts.netloc:
        return None
    return f"{parts.scheme}://{parts.netloc}"


def rejection_reason(method: str, headers: Mapping[str, str], host: str) -> str | None:
    """Why a request must be refused, or None to let it through. `host` is the Host header,
    which TrustedHostMiddleware has already checked."""
    if method.upper() in _SAFE_METHODS:
        return None
    fetch_site = headers.get("sec-fetch-site")
    if fetch_site is not None and fetch_site != "same-origin":
        return f"Sec-Fetch-Site is {fetch_site!r}, not same-origin"
    own_origin = f"http://{host}"
    origin = headers.get("origin")
    if origin is not None:
        # "null" is sent by sandboxed or redirected contexts and is never accepted.
        return None if origin == own_origin else f"Origin {origin!r} is not this app"
    referer = headers.get("referer")
    if referer is not None and _origin_of(referer) == own_origin:
        return None
    return "no Origin or Referer proving the request came from this app"


# A foreign page could frame this app and trick the owner into clicking Save or Export. Those
# clicks are same-origin, so the check above cannot see them; refusing to be framed does.
# frame-ancestors is the current control; X-Frame-Options covers older browsers.
SECURITY_HEADERS = {
    "Content-Security-Policy": "frame-ancestors 'none'",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
}


def install_guard(app: FastAPI) -> None:
    @app.middleware("http")
    async def refuse_foreign_posts(request: Request, call_next):
        reason = rejection_reason(request.method, request.headers, request.headers.get("host", ""))
        if reason:
            response = PlainTextResponse(f"Refused: {reason}", status_code=403)
        else:
            response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    # Added last, so it runs first: a wrong Host (DNS rebinding) never reaches the check above.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=LOCAL_HOSTS)
