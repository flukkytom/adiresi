#!/usr/bin/env python3
"""Live endpoint sweep — run against any deployed API.

    ADIRESI_KEY=adr_… python3 scripts/smoke.py
    ADIRESI_BASE=http://localhost:8000 ADIRESI_KEY=… python3 scripts/smoke.py

Without ADIRESI_KEY it falls back to the VITE_DEMO_KEY in apps/site/.env.
Exits non-zero on any failure; safe to run post-deploy.
"""

import json
import os
import re
import sys
import urllib.request
import uuid
from pathlib import Path

BASE = os.environ.get("ADIRESI_BASE", "https://api.adiresi.com.ng").rstrip("/")

KEY = os.environ.get("ADIRESI_KEY", "").strip()
if not KEY:
    env_file = Path(__file__).resolve().parents[1] / "apps" / "site" / ".env"
    m = re.search(r"VITE_DEMO_KEY=(\S+)", env_file.read_text())
    KEY = m.group(1).strip()

PASS, FAIL = [], []


def call(name, method, path, body=None, expect=200, nokey=False):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    if not nokey:
        req.add_header("X-API-Key", KEY)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status, payload = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, payload = e.code, e.read()
    except Exception as e:
        FAIL.append((name, f"EXC {e}"))
        print(f"  FAIL {name}: {e}")
        return None
    try:
        js = json.loads(payload)
    except ValueError:
        js = payload[:80]
    if status == expect:
        PASS.append(name)
        preview = str(js)[:110].replace("\n", " ")
        print(f"  ok   {name} [{status}] {preview}")
    else:
        FAIL.append((name, f"{status} (want {expect})"))
        print(f"  FAIL {name} [{status}] {str(js)[:140]}")
    return js


print("== public ==")
call("healthz", "GET", "/healthz", nokey=True)
call("stats/public", "GET", "/v1/stats/public", nokey=True)
call("docs", "GET", "/docs", nokey=True)
call("postcode-card.svg", "GET",
     "/v1/postcode-card.svg?code=FC-02-C40-EY-24&address=test", nokey=True)

print("== resolve / suggest ==")
call("suggest", "GET", "/v1/suggest?q=eko+hotel")
call("suggest-session", "GET", f"/v1/suggest?q=eko+hotel&session={uuid.uuid4()}")
call("resolve-text", "POST", "/v1/resolve", {"text": "Eko Hotel, Victoria Island"})
call("resolve-pin", "POST", "/v1/resolve",
     {"coordinates": {"lat": 6.4281, "lng": 3.4219}})
pend = call("resolve-pending", "POST", "/v1/resolve",
            {"coordinates": {"lat": 6.6027, "lng": 3.2887}})
if pend and pend.get("nearest_coded_m") is not None:
    print(f"       nearest_coded_m = {pend['nearest_coded_m']}")
elif pend:
    print(f"       nearest_coded_m = None (nothing within 2km) msg={pend.get('message','')[:90]}")

print("== precision gate ==")
gate = call("resolve-coarse-country", "POST", "/v1/resolve", {"text": "Nigeria"})
if gate:
    if gate.get("status") == "needs_pin":
        print(f"       gate ok: needs_pin — {(gate.get('message') or '')[:80]}")
    else:
        FAIL.append(("resolve-coarse-country", f"status={gate.get('status')}"))
        print(f"  FAIL gate: {gate.get('status')} {(gate.get('message') or '')[:90]}")
call("resolve-coarse-state", "POST", "/v1/resolve", {"text": "Lagos"})

print("== pending dedupe (same point twice) ==")
call("pend-dedupe-1", "POST", "/v1/resolve",
     {"coordinates": {"lat": 6.7001234, "lng": 3.2991234}})
call("pend-dedupe-2", "POST", "/v1/resolve",
     {"coordinates": {"lat": 6.7001234, "lng": 3.2991234}})

print("== geo ==")
call("geo-search", "GET", "/v1/geo/search?q=lekki")
call("geo-nearby", "GET", "/v1/geo/nearby?lat=6.4281&lng=3.4219&radius=500")
call("geo-reverse", "GET", "/v1/geo/reverse?lat=6.4281&lng=3.4219")
call("geo-lookup-unknown", "GET", "/v1/geo/lookup/OG-01-A01-AA-01", expect=404)
call("geo-distance", "GET",
     "/v1/geo/distance?from=6.4281,3.4219&to=6.6018,3.3515&mode=driving")

print("== legacy zip ==")
call("legacy-zip", "GET", "/v1/legacy-zip/100001")
call("legacy-zip-miss", "GET", "/v1/legacy-zip/999999", expect=404)

print("== validate ==")
call("validate-phone", "GET", "/v1/validate/phone?number=08031234567")
call("validate-email", "GET", "/v1/validate/email?address=test@adiresi.com.ng")

print("== watch / vault ==")
w = call("watch", "POST", "/v1/watch",
         {"coordinates": {"lat": 6.6027, "lng": 3.2887}, "contact": "+2348000000001"},
         expect=201)
if w:
    print(f"       watch status={w.get('status')} msg={(w.get('message') or '')[:80]}")
call("vault-lookup", "GET", "/v1/vault/lookup?handle=08031234567")

print("== capture ==")
cap = call("capture-create", "POST", "/v1/capture",
           {"customer_ref": "smoke-test", "ttl_hours": 1})
if cap and cap.get("token"):
    tok = cap["token"]
    call("capture-status", "GET", f"/v1/capture/{tok}", nokey=True)
    call("capture-qr", "GET", f"/v1/capture/{tok}/qr.png", nokey=True)

print("== geofences ==")
f = call("fence-create", "POST", "/v1/geofences",
         {"name": "smoke", "lat": 6.4281, "lng": 3.4219, "radius_m": 500},
         expect=201)
if f and f.get("id"):
    fid = f["id"]
    call("fence-list", "GET", "/v1/geofences")
    call("fence-ping-inside", "POST", "/v1/geofences/ping",
         {"asset_id": "smoke-asset", "lat": 6.4281, "lng": 3.4219})
    call("fence-ping-outside", "POST", "/v1/geofences/ping",
         {"asset_id": "smoke-asset", "lat": 6.5, "lng": 3.5})
    call("fence-delete", "DELETE", f"/v1/geofences/{fid}", expect=204)

print("== cleanse ==")
job = call("cleanse-create", "POST", "/v1/cleanse",
           {"addresses": ["Eko Hotel Victoria Island", "1 Adeola Odeku VI"]},
           expect=202)
if job and job.get("job_id"):
    call("cleanse-status", "GET", f"/v1/cleanse/{job['job_id']}")

print("== MCP ==")
mcp = call("mcp-tools-list", "POST", "/mcp", {
    "jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {},
})
if isinstance(mcp, dict) and "result" in mcp:
    tools = mcp["result"].get("tools", [])
    print(f"       MCP tools exposed: {len(tools)}")

print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
for n, err in FAIL:
    print(f"  FAILED: {n} → {err}")
sys.exit(1 if FAIL else 0)
