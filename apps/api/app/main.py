import logging
import os
import sys
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from app import mcp_server
from app.config import get_settings
from app.db import create_all
from app.routers import (
    auth,
    capture,
    cleanse,
    deliver,
    fences,
    geo,
    keys,
    leads,
    legacy,
    resolve,
    stats,
    suggest,
    validate,
    vault,
    watch,
    webhooks,
)
from app.schemas import HealthResponse

log = logging.getLogger(__name__)
settings = get_settings()


_mcp_routes = mcp_server.routes()


def configured_workers() -> int:
    """Worker count uvicorn was started with: `--workers N` on the command
    line, else the WEB_CONCURRENCY env var it honours, else 1."""
    argv = sys.argv
    for i, arg in enumerate(argv):
        if arg.startswith("--workers="):
            value = arg.split("=", 1)[1]
        elif arg in ("--workers", "-w") and i + 1 < len(argv):
            value = argv[i + 1]
        else:
            continue
        try:
            return max(int(value), 1)
        except ValueError:
            return 1
    try:
        return max(int(os.environ.get("WEB_CONCURRENCY", "1")), 1)
    except ValueError:
        return 1


MULTI_WORKER_WARNING = (
    "API started with %d workers but the rate limiter (main._rate_hits) and the "
    "OAuth exchange codes (routers.auth._exchange_codes) live in process memory. "
    "Limits will be per-worker and sign-in will fail whenever the exchange lands "
    "on a different worker than the callback. Run a single process per container "
    "and scale horizontally, or move both to Redis/Postgres first."
)


def warn_if_multi_worker() -> bool:
    """Log the single-process constraint when it is being violated; True if it was."""
    workers = configured_workers()
    if workers > 1:
        log.warning(MULTI_WORKER_WARNING, workers)
        return True
    return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    warn_if_multi_worker()
    await create_all()
    async with mcp_server.mcp.session_manager.run():
        yield


app = FastAPI(
    title="Adiresi API",
    version="0.1.0",
    description=(
        "Postcodes and geographic data originate from the official NIPOST "
        "digital postcode system served through their gateway; accuracy and "
        "completeness of results depend on what NIPOST publishes."
    ),
    lifespan=lifespan,
    docs_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

_RATE_LIMIT_PATHS = {
    "/v1/resolve",
    "/v1/suggest",
    "/v1/early-access",
    "/v1/watch",
    "/v1/cleanse",
    "/v1/send",
    "/mcp",
}
_RATE_LIMIT_PREFIXES = ("/v1/legacy-zip", "/v1/postcode-card", "/v1/geo")
_RATE_LIMIT_RPM = 40
# Per-process state. The deployment runs ONE uvicorn worker per container
# (Dockerfile CMD) and scales by adding containers, each with its own window;
# with `--workers N` the limit silently becomes N x 40 rpm. `lifespan` logs a
# warning if it detects that. Same constraint as `routers.auth._exchange_codes`.
_rate_hits: dict[str, deque[float]] = defaultdict(deque)

# Public (unauthenticated) surface — where bots actually hit. Key-gated
# endpoints are already covered by per-key quotas, so Shield skips them.
_SHIELD_PATHS = {"/v1/early-access", "/v1/send", "/v1/watch"}
_SHIELD_PREFIXES = ("/v1/capture/", "/v1/postcode-card", "/v1/geo", "/v1/legacy-zip")


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    """DruXShield on public paths, then the per-key sliding-window limit."""
    path = request.url.path
    if path in _SHIELD_PATHS or path.startswith(_SHIELD_PREFIXES):
        from app.integrations.shield import score_request

        fwd = request.headers.get("x-forwarded-for")
        ip = (fwd.split(",")[0].strip() if fwd else None) or (
            request.client.host if request.client else ""
        )
        verdict = await score_request(
            ip,
            request.headers.get("user-agent", ""),
            path,
            request.method,
            settings,
        )
        if verdict:
            action = verdict.get("action")
            if action in {"block", "challenge"}:
                log.info(
                    "shield %s score=%s type=%s ip=%s %s %s",
                    action,
                    verdict.get("score"),
                    verdict.get("type"),
                    ip,
                    request.method,
                    path,
                )
                # Enforce on mutations only — public GETs (cards, geo,
                # capture views) are our developer surface; a curl UA must
                # not 403 a developer exploring the API. Log them instead.
                if settings.drux_enforce and request.method in {
                    "POST",
                    "PUT",
                    "PATCH",
                    "DELETE",
                }:
                    # docs: return 403 on "block" or "challenge"
                    return JSONResponse({"detail": "Access denied"}, status_code=403)
    limited = path in _RATE_LIMIT_PATHS or path.startswith(_RATE_LIMIT_PREFIXES)
    if request.url.path == "/mcp":
        mcp_server.stash_key(request)
    if limited and request.method != "OPTIONS":
        now = time.monotonic()
        fwd = request.headers.get("x-forwarded-for")
        ip = (
            (fwd.split(",")[0].strip() if fwd else None)
            or (request.client.host if request.client else "?")
        )
        key = request.headers.get("x-api-key")
        # Key only → every user of a shared public key would share one bucket.
        ident = f"{key}|{ip}" if key else ip
        if len(_rate_hits) > 10_000:  # bound the map — drop idle identities
            stale = [k for k, hits in _rate_hits.items() if not hits or now - hits[-1] > 60]
            for k in stale:
                del _rate_hits[k]
        q = _rate_hits[ident]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= _RATE_LIMIT_RPM:
            return JSONResponse(
                {"detail": "Rate limit exceeded — 40 requests/min"},
                status_code=429,
            )
        q.append(now)
    response = await call_next(request)
    if request.url.path.startswith("/v1/"):
        await _record_usage(request, response)
    return response


async def _record_usage(request: Request, response) -> None:
    """One UsageEvent per served /v1 call — feeds dashboards, quotas, counters."""
    from app.db import SessionLocal
    from app.deps import hash_key
    from app.models import UsageEvent

    raw_key = request.headers.get("x-api-key")
    ident = hash_key(raw_key) if raw_key else "public"
    route = request.scope.get("route")
    endpoint = getattr(route, "path", request.url.path)
    try:
        async with SessionLocal() as db:
            db.add(
                UsageEvent(
                    ident=ident,
                    endpoint=endpoint,
                    method=request.method,
                    status=response.status_code,
                )
            )
            await db.commit()
    except Exception:  # noqa: BLE001 — metering must never break a response
        pass

app.include_router(resolve.router)
app.include_router(suggest.router)
app.include_router(capture.router)
app.include_router(webhooks.router)
app.include_router(leads.router)
app.include_router(watch.router)
app.include_router(cleanse.router)
app.include_router(legacy.router)
app.include_router(deliver.router)
app.include_router(auth.router)
app.include_router(keys.router)
app.include_router(geo.router)
app.include_router(stats.router)
app.include_router(vault.router)
app.include_router(fences.router)
app.include_router(validate.router)

# MCP endpoint for AI agents — streamable HTTP at /mcp, X-API-Key auth.
app.router.routes.extend(_mcp_routes)


SWAGGER_HEAD_INJECTION = """
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link
  href="https://fonts.googleapis.com/css2?family=Sora:ital,wght@0,100..800;1,100..800&display=swap"
  rel="stylesheet"
/>
<style>
  .swagger-ui, .swagger-ui * {
    font-family: "Sora", ui-sans-serif, system-ui, sans-serif !important;
  }
  .swagger-ui code, .swagger-ui pre, .swagger-ui .microlight,
  .swagger-ui .microlight * {
    font-family: ui-monospace, "SF Mono", Consolas, monospace !important;
  }
  .swagger-ui .topbar { display: none; }
  .adr-top {
    display: flex; align-items: center; gap: 9px;
    background: #0f1a13; color: #e8f0ea; padding: 11px 22px;
    font-family: "Sora", sans-serif;
  }
  .adr-top .t { font-size: 16px; font-weight: 800; letter-spacing: -0.02em; }
  .adr-top .t span { color: #00c46a; }
  .adr-top .lbl {
    font-size: 10px; font-weight: 600; letter-spacing: 0.12em;
    text-transform: uppercase; color: #6f8a7b;
    border: 1px solid #1e3227; border-radius: 999px; padding: 3px 9px;
  }
  .adr-top a {
    margin-left: auto; color: #9fb3a7; font-size: 12.5px;
    text-decoration: none; font-weight: 500;
  }
  .adr-top a:hover { color: #00d977; }
</style>
"""

DOCS_BRAND_BAR = """
<div class="adr-top">
  <svg viewBox="0 0 32 32" width="22" height="22" aria-hidden="true">
    <circle cx="16" cy="16" r="15.5" fill="#00c46a"/>
    <path d="M16 8.5 9.5 23.5M16 8.5l6.5 15M12.3 18.7h7.4"
          stroke="#04110a" stroke-width="2.8" stroke-linecap="round" fill="none"/>
  </svg>
  <span class="t">&#192;d&#237;r&#7865;&#768;s&#236;<span>.</span></span>
  <span class="lbl">API docs</span>
  <span class="lbl" style="color:#00c46a;border-color:#1e4a32">beta</span>
  <a href="https://adiresi.com.ng">adiresi.com.ng &rarr;</a>
</div>
"""


@app.get("/docs", include_in_schema=False)
async def swagger_docs() -> HTMLResponse:
    """Stock Swagger UI with the brand font + logo bar injected."""
    resp = get_swagger_ui_html(openapi_url="/openapi.json", title="Adiresi API — docs")
    html = resp.body.decode()
    html = html.replace("</head>", f"{SWAGGER_HEAD_INJECTION}</head>")
    html = html.replace('<div id="swagger-ui">', f"{DOCS_BRAND_BAR}<div id=\"swagger-ui\">")
    return HTMLResponse(html)


@app.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    mode = "mock" if (settings.nipost_mock or not settings.nipost_api_key) else "live"
    return HealthResponse(nipost=mode)


WIDGET_JS = Path(__file__).resolve().parent.parent.parent / "widget" / "dist" / "adiresi-widget.js"


@app.get("/v1/widget.js", include_in_schema=False)
async def widget_js() -> FileResponse:
    """Serve the built widget bundle."""
    if not WIDGET_JS.exists():
        raise HTTPException(404, "Widget bundle not built — run `pnpm -r build` at the repo root")
    return FileResponse(
        WIDGET_JS,
        media_type="application/javascript",
        headers={"Cache-Control": "public, max-age=60"},
    )
