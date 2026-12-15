# ADR 0010: Local web stack and a guard for the local server

Status: accepted (owner approved the plan, 2026-11-18). Date: 2026-11-18.

## Context
The owner found the CLI content step confusing on a first real paste, so a small web page for one book starts before the M1 upload (FR-32, FR-33, FR-90 in part; ROADMAP Phase 4). ARCHITECTURE §2 already names FastAPI, Jinja2 and HTMX (ADR-3), but none of them, nor a server or a form parser, was in `pyproject.toml`. Adding them is a Decision.

A page that writes to the book database also opens a new risk. The server listens on this PC only, yet the owner's browser can reach it, so a page on any other site could send it a form. That form could write lists into the append-only provenance log, which is the evidence behind the AI disclosure.

## Decision
- **Runtime dependencies:** `fastapi`, `jinja2` (needed for templates [9]), `python-multipart` (needed for form data [9]) and `uvicorn`. **Dev:** `httpx` (needed for the test client [9]). Lower bounds only, as for the other dependencies; `uv.lock` pins the versions.
- **htmx 2.0.11 is copied into `puzzlebook/web/static/`**, with its licence (0BSD, from the project's v2.0.11 `LICENSE` file), and never loaded from a CDN. The htmx docs offer both ways [10]. A CDN would make every page view an outside request, against ADR-8.
- **Guard for the local server:**
  1. Listen on `127.0.0.1` only; uvicorn's default [11], and the `serve` command has no `--host` option.
  2. `TrustedHostMiddleware` allows only the `Host` values `127.0.0.1` and `localhost` [8], so a rebound DNS name is refused with 400 [7].
  3. `web/guard.py` refuses a POST unless it comes from the app's own pages. It follows OWASP [5]: a `Sec-Fetch-Site` other than `same-origin` is refused [6]; otherwise `Origin` must equal the app's own origin, or, when it is absent, so must the origin of `Referer`. A missing header or `Origin: null` is not accepted as proof. GET, HEAD and OPTIONS pass; no route changes state on GET.
- **Output is escaped.** `Jinja2Templates(directory=...)` turns autoescape on for `.html` [8], and a pasted reply is shown back on the page. No template uses `|safe`.
- **The export download takes a name from a fixed list of six files**, and the book slug is limited to `[a-z0-9-]`, so no path from the browser is ever opened.

## Alternatives rejected
- **A CSRF token in every form.** The OWASP sheet lists tokens as the main defence [5]. It would work, but needs a session or signed cookie and a hidden field in every form; for one local user the header check gives the same protection with no state. If a proxy ever strips `Origin` (OWASP warns it can happen [5]), a token becomes the better choice.
- **Trusting the loopback bind alone.** It stops other computers, not the owner's own browser.
- **Loading htmx from a CDN.** Smaller repository, but an outside request on every page.
- **Flask, or Starlette alone.** Not weighed in depth: FastAPI was already the choice in ADR-3, and the owner's resume point names it.

## Trade-off accepted
- Four runtime dependencies and one dev dependency, plus their own dependencies (`uv.lock` grew by 286 lines).
- A browser that sends neither `Origin` nor `Referer` on a POST (very old, or one with both disabled) is refused. Modern browsers send `Origin` on a same-origin POST; this was seen working in a real browser.
- `localhost` is allowed as a host name; if something on this PC resolves it elsewhere, the guard would not notice. The bind to 127.0.0.1 limits the harm.
- The test client warns that `httpx` with Starlette's `TestClient` is deprecated in favour of `httpx2` (seen in the first test run). The tests pass; the move is left for when FastAPI's own page says so.
- The guard has pure-function tests and one live check with curl and a browser, not a security audit.

## Sources and gaps
[5] OWASP CSRF Prevention Cheat Sheet; [6] W3C Fetch Metadata Request Headers (working draft); [7] Jackson et al., DNS rebinding; [8] Starlette, Middleware and Templates pages; [9] FastAPI, Form Data, Templates and Testing pages; [10] htmx docs; [11] uvicorn settings. All opened 2026-11-18; details in REFERENCES.md.
Gaps: the W3C draft has no section on CSRF defence, so it is cited only for the `Sec-Fetch-Site` values. The abstract page of the DNS-rebinding paper names host-name authorisation as a defence but does not describe a `Host` header check, so the `TrustedHostMiddleware` choice rests on the Starlette docs and on that paper's general argument, not on a source that states it. No paper on CSRF against local development servers was found. The htmx page does not state a licence; the 0BSD text comes from the project's own `LICENSE` file, and the script was fetched from the npm CDN copy without comparing it to a published checksum.
