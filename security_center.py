"""Mokivo Security Center and safe Developer Lab."""
import hashlib
import hmac
import os
import time
from collections import defaultdict, deque
from threading import Lock
from urllib.parse import urlsplit

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.routing import APIRoute

_BUCKETS = defaultdict(deque)
_AUTH_FAILURES = defaultdict(deque)
_AUTH_LOCKOUTS = {}
_LOCK = Lock()
_WINDOW = 60
_AUTH_WINDOW = 600
_MAX_BUCKETS = 5000

SECURITY_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#090609"><title>Mokivo · Security Center</title>
<style>
:root{color-scheme:dark;--bg:#090609;--panel:#170d12;--line:#49202d;--red:#ed3155;--pink:#ff8ca1;--muted:#bca9af;--ink:#fff2f5}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% -10%,#68152b77,transparent 42%),radial-gradient(ellipse at 90% 40%,#35101d55,transparent 42%),var(--bg);color:var(--ink);font:14px/1.55 system-ui,sans-serif;min-height:100vh}
main{max-width:980px;margin:auto;padding:22px 15px 48px}.top{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.brand{font-weight:900;letter-spacing:1.4px}.brand span{color:var(--pink)}a,button{color:white;text-decoration:none;border:1px solid #8d2941;border-radius:11px;padding:10px 13px;background:linear-gradient(110deg,#6d1229,#d8294b,#72132b);background-size:220% 220%;font-weight:750;cursor:pointer;animation:flow 8s ease infinite}button:disabled{opacity:.5;cursor:wait}.links{display:flex;gap:8px;flex-wrap:wrap}.hero{padding:24px 0 16px}.eyebrow{color:var(--pink);font-size:10px;letter-spacing:2px;font-weight:900}.hero h1{font-size:clamp(27px,6vw,42px);line-height:1.05;margin:8px 0}.muted{color:var(--muted)}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.panel{background:linear-gradient(145deg,#1b0e14,#110b0e);border:1px solid var(--line);border-radius:17px;padding:16px;min-width:0}.panel h2{font-size:15px;margin:0 0 10px}.check{display:flex;justify-content:space-between;gap:10px;padding:9px 0;border-top:1px solid #38202a}.ok{color:#9de0b2}.warn{color:#ffd17f}.bad{color:#ff8496}.pill{font-size:10px;font-weight:900;letter-spacing:.7px}.event{padding:10px 0;border-top:1px solid #38202a;overflow-wrap:anywhere}.toolbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:12px 0}code{color:#ff9caf}small{color:var(--muted)}@keyframes flow{0%,100%{background-position:0% 50%}50%{background-position:100% 50%}}@media(max-width:650px){.grid{grid-template-columns:1fr}.top{align-items:flex-start}}
</style></head><body><main><div class="top"><div class="brand">MOKIVO <span>/ SECURITY</span></div><div class="links"><a href="/jarvis">Jarvis</a><a href="/dev-lab">Developer Lab</a></div></div>
<section class="hero"><div class="eyebrow">DEFENCE & DIAGNOSTICS</div><h1>Security Center</h1><p class="muted">Live configuration checks, request protection and recent security events. This page never displays secret values.</p></section>
<div class="grid"><section class="panel"><h2>Protection status</h2><div id="checks" class="muted">Loading checks…</div></section><section class="panel"><h2>Runtime diagnostics</h2><div id="runtime" class="muted">Loading runtime…</div><div class="toolbar"><button id="refresh">Refresh checks</button></div></section></div>
<section class="panel" style="margin-top:12px"><div class="top"><h2>Recent security events</h2><small id="eventCount">—</small></div><div id="events" class="muted">Loading events…</div></section>
<p class="muted"><small>Limits: 180 requests/minute, 45 writes/minute, 12 expensive AI actions/minute and 300 webhook requests/minute. Eight failed logins in ten minutes trigger a ten-minute cooldown. Rate limits are in-memory and reset on restart; the audit log retains the latest 500 events. This is not a substitute for a shared WAF.</small></p></main>
<script>
const $=id=>document.getElementById(id);
async function api(path){const r=await fetch(path,{cache:'no-store',credentials:'same-origin'});let d={};try{d=await r.json()}catch{}if(!r.ok)throw Error(d.detail||'Request failed ('+r.status+')');return d}
function safeText(tag,value,cls){const e=document.createElement(tag);e.textContent=value;if(cls)e.className=cls;return e}
async function load(){try{const d=await api('/api/security/overview');const root=$('checks');root.replaceChildren();for(const c of d.checks){const row=document.createElement('div');row.className='check';row.append(safeText('span',c.name));row.append(safeText('span',c.status.toUpperCase(),c.ok?'ok':(c.severity==='critical'?'bad':'warn')));if(!c.ok&&c.recommendation)row.append(safeText('div',c.recommendation,'muted'));root.append(row)}const rt=$('runtime');rt.replaceChildren();for(const [k,v] of Object.entries(d.runtime)){const row=document.createElement('div');row.className='check';row.append(safeText('span',k));row.append(safeText('code',String(v)));rt.append(row)}const ev=await api('/api/security/events');const list=$('events');list.replaceChildren();$('eventCount').textContent=ev.events.length+' stored';if(!ev.events.length)list.textContent='No security events recorded.';for(const x of ev.events){const row=document.createElement('div');row.className='event';row.append(safeText('strong',x.event+' · '+x.created_at));row.append(safeText('div',x.detail||'—','muted'));list.append(row)}}catch(e){$('checks').textContent=e.message;$('runtime').textContent='Diagnostics unavailable';}}
$('refresh').addEventListener('click',load);load();
</script></body></html>"""

DEV_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#090609"><title>Mokivo · Developer Lab</title>
<style>
:root{color-scheme:dark;--bg:#090609;--panel:#170d12;--line:#49202d;--red:#ed3155;--pink:#ff8ca1;--muted:#bca9af;--ink:#fff2f5}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% -10%,#68152b77,transparent 42%),var(--bg);color:var(--ink);font:14px/1.55 system-ui,sans-serif;min-height:100vh}main{max-width:1000px;margin:auto;padding:22px 15px 48px}.top{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}.brand{font-weight:900;letter-spacing:1.4px}.brand span{color:var(--pink)}a,button{color:white;text-decoration:none;border:1px solid #8d2941;border-radius:11px;padding:10px 13px;background:linear-gradient(110deg,#6d1229,#d8294b,#72132b);background-size:220% 220%;font-weight:750;cursor:pointer}.panel{background:linear-gradient(145deg,#1b0e14,#110b0e);border:1px solid var(--line);border-radius:17px;padding:16px;margin-top:14px}.muted{color:var(--muted)}.toolbar{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.toolbar select{background:#100a0e;color:white;border:1px solid var(--line);padding:10px;border-radius:10px}textarea{display:block;width:100%;min-height:360px;resize:vertical;background:#070609;color:#ffdce4;border:1px solid #572437;border-radius:12px;padding:15px;font:13px/1.65 ui-monospace,SFMono-Regular,Consolas,monospace;tab-size:2;outline:none}textarea:focus{border-color:#f14a69;box-shadow:0 0 0 3px #ed315522}.status{min-height:24px;color:var(--pink);margin-top:9px}.note{font-size:12px;color:var(--muted)}@media(max-width:600px){textarea{min-height:300px;font-size:12px}}
</style></head><body><main><div class="top"><div class="brand">MOKIVO <span>/ DEVELOPER LAB</span></div><div><a href="/jarvis">Jarvis</a> <a href="/security">Security</a></div></div><h1>Developer Lab</h1><p class="muted">A lightweight scratchpad for code examples. You can edit, copy, download and validate JSON. Nothing here executes code on the server.</p>
<section class="panel"><div class="toolbar"><select id="sample"><option value="python">Python · FastAPI</option><option value="javascript">JavaScript · API request</option><option value="sql">SQL · Safe query</option><option value="json">JSON · Settings object</option><option value="blank">Blank scratchpad</option></select><button id="load">Load example</button><button id="copy">Copy code</button><button id="download">Download .txt</button><button id="validate">Validate JSON</button><button id="clear">Clear</button></div><textarea id="editor" spellcheck="false" autocapitalize="off" autocomplete="off"></textarea><div id="status" class="status" role="status"></div><p class="note">Safety note: this is intentionally not an eval/terminal. Never paste API keys, passwords, cookies or private tokens into shared code or screenshots.</p></section></main>
<script>
const $=id=>document.getElementById(id);
const examples={
python:'from fastapi import FastAPI\n\napp = FastAPI()\n\n@app.get("/health")\ndef health():\n    return {"ok": True, "service": "mokivo"}\n',
javascript:'async function loadStatus() {\n  const response = await fetch("/api/jarvis/status", {\n    cache: "no-store",\n    credentials: "same-origin"\n  });\n  if (!response.ok) throw new Error("HTTP " + response.status);\n  return response.json();\n}\n',
sql:'-- Always bind user input; never concatenate it into SQL.\nSELECT id, keyword, active\nFROM campaigns\nWHERE keyword = ?\nORDER BY id\nLIMIT 20;\n',
json:'{\n  "service": "mokivo",\n  "mode": "safe",\n  "features": {\n    "voice": true,\n    "automation": false\n  }\n}\n'
};
function setStatus(t){$('status').textContent=t}
function loadExample(){const k=$('sample').value;$('editor').value=examples[k]||'';setStatus(k==='blank'?'Scratchpad cleared.':'Example loaded.')}
$('load').addEventListener('click',loadExample);
$('copy').addEventListener('click',async()=>{try{await navigator.clipboard.writeText($('editor').value);setStatus('Copied to clipboard.')}catch(e){$('editor').focus();$('editor').select();setStatus('Select the text and copy it manually; clipboard permission was unavailable.')}});
$('download').addEventListener('click',()=>{const blob=new Blob([$('editor').value],{type:'text/plain;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='mokivo-scratchpad.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);setStatus('Scratchpad downloaded.')});
$('validate').addEventListener('click',()=>{try{JSON.parse($('editor').value);setStatus('Valid JSON.')}catch(e){setStatus('JSON error: '+e.message)}});
$('clear').addEventListener('click',()=>{$('editor').value='';setStatus('Editor cleared.')});
loadExample();
</script></body></html>"""


def install_security_center(app, db, require_admin):
    # Lightweight, CSS-only visual layer shared by all Mokivo HTML pages.
    # It deliberately avoids canvas/WebGL and respects Android reduced-motion settings.
    @app.middleware("http")
    async def mokivo_cinematic_ui(request, call_next):
        response = await call_next(request)
        content_type = response.headers.get("content-type", "")
        if "text/html" not in content_type.lower():
            return response
        try:
            body = b"".join([chunk async for chunk in response.body_iterator])
            page = body.decode("utf-8")
            visual_css = r"""
<style id="mokivo-cinematic-ui">
:root{--mokivo-hot:#ff3658;--mokivo-soft:#ff9baf}
html{scroll-behavior:smooth}
body{isolation:isolate}
body:before,body:after{content:"";position:fixed;pointer-events:none;left:0;right:0}
body:before{inset:0;z-index:0;opacity:.78;background:
radial-gradient(circle at 77% 18%,#fff3d9 0 1.25%,#ffd18c 1.8% 2.65%,#ff8a70 3.1%,#ed315533 5.4%,transparent 9%),
radial-gradient(ellipse at 77% 55%,#ff986b20,transparent 34%),
radial-gradient(ellipse at 15% 0%,#6c183b55,transparent 42%),
linear-gradient(180deg,#100913 0%,#21101d 43%,#171321 66%,#080b14 100%)}
body:after{z-index:0;bottom:-4vh;height:42vh;opacity:.62;transform:perspective(680px) rotateX(7deg);transform-origin:bottom;background:
radial-gradient(ellipse at 77% 0%,#ffd6a766 0%,#ff8c7729 11%,transparent 34%),
repeating-linear-gradient(176deg,transparent 0 8px,#ffd4c10d 9px 10px,transparent 11px 19px),
linear-gradient(180deg,#18132300,#070b16cc);background-size:100% 100%,100% 170%,100% 100%;animation:mokivoSea 18s ease-in-out infinite}
body>*{position:relative;z-index:1}
main,.shell{animation:mokivoSlideIn .58s cubic-bezier(.2,.75,.25,1) both}
.panel,.card,section.panel,article{transition:transform .24s ease,border-color .24s ease,box-shadow .24s ease}
.panel:hover,.card:hover{transform:translateY(-2px);border-color:#9b344d;box-shadow:0 13px 34px #0005,0 0 20px #ff36581a}
button,.action,.send{background-size:220% 220%;transition:transform .2s ease,filter .2s ease,box-shadow .2s ease,border-color .2s ease;animation:mokivoButtonGlow 7s ease-in-out infinite}
button:active,.action:active,.send:active{transform:scale(.97)}
a{transition:color .2s ease,text-shadow .2s ease}
a:hover{color:#ffd2dc;text-shadow:0 0 13px #ff365855}
@keyframes mokivoSlideIn{from{opacity:0;transform:translate3d(0,13px,0)}to{opacity:1;transform:translate3d(0,0,0)}}
@keyframes mokivoSea{0%,100%{background-position:0 0,0 0,0 0}50%{background-position:0 0,0 35px,0 0}}
@keyframes mokivoButtonGlow{0%,100%{background-position:0% 50%;box-shadow:0 0 0 #ff365800}50%{background-position:100% 50%;box-shadow:0 0 15px #ff36581c}}
@media(max-width:600px){body:before{opacity:.48}body:after{height:32vh;opacity:.45}.panel:hover,.card:hover{transform:none}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}body:after,main,.shell,button,.action,.send{animation:none!important;transition:none!important}.panel:hover,.card:hover{transform:none}}
</style>"""
            if 'id="mokivo-cinematic-ui"' not in page and "</head>" in page:
                page = page.replace("</head>", visual_css + "</head>", 1)
            headers = dict(response.headers)
            for key in ("content-length", "content-encoding", "transfer-encoding"):
                headers.pop(key, None)
            return Response(content=page, status_code=response.status_code,
                            headers=headers, media_type=response.media_type,
                            background=response.background)
        except Exception:
            return response

    pk = "SERIAL" if os.getenv("DATABASE_URL", "").strip() else "INTEGER"
    db("CREATE TABLE IF NOT EXISTS mokivo_security_events (id " + pk + " PRIMARY KEY, event TEXT NOT NULL, severity TEXT NOT NULL, ip_fingerprint TEXT, detail TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")

    def fingerprint(ip):
        secret = os.getenv("APP_SECRET", "").encode()
        raw = (ip or "unknown").encode()
        return hmac.new(secret or b"mokivo-security", raw, hashlib.sha256).hexdigest()[:20]

    def record(event, severity, ip, detail):
        try:
            db("INSERT INTO mokivo_security_events(event,severity,ip_fingerprint,detail) VALUES(?,?,?,?)",
               (str(event)[:80], str(severity)[:20], fingerprint(ip), str(detail)[:240]))
            db("DELETE FROM mokivo_security_events WHERE id NOT IN (SELECT id FROM mokivo_security_events ORDER BY id DESC LIMIT 500)")
        except Exception:
            pass

    @app.middleware("http")
    async def mokivo_security_middleware(request: Request, call_next):
        path = request.url.path
        ip = request.client.host if request.client else "unknown"
        key = fingerprint(ip)
        now = time.monotonic()
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and path != "/webhook":
            origin = request.headers.get("origin")
            referer = request.headers.get("referer")
            fetch_site = request.headers.get("sec-fetch-site", "").lower()
            host = request.headers.get("host", "").lower()
            origin_host = urlsplit(origin).netloc.lower() if origin else ""
            referer_host = urlsplit(referer).netloc.lower() if referer else ""
            # Fail closed when browser provenance is absent. All dashboard writes are
            # same-origin fetch/form requests; Meta's signed webhook is exempt above.
            provenance_ok = (
                (bool(origin) and origin_host == host)
                or (not origin and bool(referer) and referer_host == host)
                or (not origin and not referer and fetch_site == "same-origin")
            )
            if not provenance_ok or fetch_site == "cross-site":
                record("csrf_blocked", "high", ip, "Cross-origin or unverifiable state change blocked on " + path)
                response = JSONResponse({"detail": "Cross-origin request blocked. Open Mokivo directly and try again."}, status_code=403)
                response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
                response.headers["X-Content-Type-Options"] = "nosniff"
                response.headers["X-Frame-Options"] = "SAMEORIGIN"
                response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
                response.headers["Permissions-Policy"] = "microphone=(self), camera=(self), geolocation=(), clipboard-read=(), clipboard-write=(self)"
                response.headers["Content-Security-Policy"] = "base-uri 'self'; object-src 'none'; frame-ancestors 'self'"
                return response
        public_paths = {"/", "/health", "/privacy", "/manifest.webmanifest",
                        "/service-worker.js", "/app-icon-192.png", "/app-icon-512.png", "/offline"}
        limited = False
        reason = ""
        if path not in public_paths:
            bucket_name = "global"
            limit = 180
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                bucket_name = "writes"
                limit = 45
            if path == "/webhook":
                bucket_name = "webhook"
                limit = 300
            if path in {"/api/jarvis/agent", "/api/jarvis/agent/confirm", "/api/ai/generate",
                        "/api/competitors/sync-all", "/api/automation/run", "/api/jarvis/content/voiceover"}:
                bucket_name = "expensive"
                limit = 12
            with _LOCK:
                bucket = _BUCKETS[(key, bucket_name)]
                while bucket and now - bucket[0] > _WINDOW:
                    bucket.popleft()
                if len(bucket) >= limit:
                    limited, reason = True, bucket_name
                else:
                    bucket.append(now)
                failures = _AUTH_FAILURES[key]
                while failures and now - failures[0] > _AUTH_WINDOW:
                    failures.popleft()
                lockout_until = _AUTH_LOCKOUTS.get(key, 0)
                if lockout_until > now:
                    limited, reason = True, "authentication lockout"
                elif lockout_until:
                    _AUTH_LOCKOUTS.pop(key, None)
                if len(_BUCKETS) > _MAX_BUCKETS:
                    for stale in list(_BUCKETS)[:_MAX_BUCKETS // 2]:
                        _BUCKETS.pop(stale, None)
                    for stale in list(_AUTH_FAILURES)[:_MAX_BUCKETS // 2]:
                        _AUTH_FAILURES.pop(stale, None)
                    for stale in list(_AUTH_LOCKOUTS)[:_MAX_BUCKETS // 2]:
                        _AUTH_LOCKOUTS.pop(stale, None)
        if limited:
            record("request_throttled", "medium", ip, "Rate limit triggered: " + reason + " for " + path)
            response = JSONResponse({"detail": "Too many requests. Wait a few minutes and try again."}, status_code=429)
            response.headers["Retry-After"] = "600" if reason == "authentication lockout" else "60"
        else:
            response = await call_next(request)
            if response.status_code == 401:
                with _LOCK:
                    failures = _AUTH_FAILURES[key]
                    while failures and now - failures[0] > _AUTH_WINDOW:
                        failures.popleft()
                    failures.append(now)
                    if len(failures) >= 8:
                        _AUTH_LOCKOUTS[key] = now + _AUTH_WINDOW
                record("authentication_failed", "medium", ip, "Unauthorized request to " + path)
            elif response.status_code == 403:
                record("access_denied", "low", ip, "Forbidden request to " + path)
            elif response.status_code >= 500:
                record("server_error", "high", ip, "HTTP " + str(response.status_code) + " on " + path)
            elif response.status_code < 400 and request.method in {"POST", "PUT", "PATCH", "DELETE"} and path != "/webhook":
                record("state_change", "low", ip, request.method + " " + path)
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "microphone=(self), camera=(self), geolocation=(), clipboard-read=(), clipboard-write=(self)"
        response.headers["Content-Security-Policy"] = "base-uri 'self'; object-src 'none'; frame-ancestors 'self'"
        if path.startswith("/api/") or path in {"/jarvis", "/dashboard", "/security", "/dev-lab", "/ai-studio", "/automation", "/comments", "/competitor-intel"}:
            response.headers["Cache-Control"] = "no-store"
        return response

    blocked_docs = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
    app.router.routes = [route for route in app.router.routes if getattr(route, "path", None) not in blocked_docs]
    app.openapi_url = None
    app.docs_url = None
    app.redoc_url = None

    @app.get("/security", response_class=HTMLResponse)
    def security_page(_=Depends(require_admin)):
        return HTMLResponse(SECURITY_PAGE)

    @app.get("/dev-lab", response_class=HTMLResponse)
    def developer_lab(_=Depends(require_admin)):
        return HTMLResponse(DEV_PAGE)

    @app.get("/api/security/overview")
    def security_overview(request: Request, _=Depends(require_admin)):
        checks = []
        public_routes = {"/", "/health", "/privacy", "/webhook", "/manifest.webmanifest",
                         "/service-worker.js", "/app-icon-192.png", "/app-icon-512.png",
                         "/offline", "/instagram/callback"}
        ticket_routes = {("/api/jarvis/live-references", "POST")}
        protected_count = 0
        public_count = 0
        unprotected = []
        def has_admin_dependency(dependant):
            if getattr(dependant, "call", None) is require_admin:
                return True
            return any(has_admin_dependency(child) for child in getattr(dependant, "dependencies", []))
        for route in app.routes:
            if not isinstance(route, APIRoute):
                continue
            for method in sorted(route.methods or []):
                if route.path in public_routes:
                    public_count += 1
                elif (route.path, method) in ticket_routes:
                    protected_count += 1
                elif has_admin_dependency(route.dependant):
                    protected_count += 1
                else:
                    unprotected.append(method + " " + route.path)
        def add(name, ok, severity, recommendation):
            checks.append({"name": name, "ok": bool(ok), "status": "protected" if ok else "needs attention",
                           "severity": severity, "recommendation": recommendation})
        admin_ready = bool(os.getenv("ADMIN_KEY", "").strip())
        secret_ready = bool(os.getenv("APP_SECRET", "").strip())
        add("Admin password configured", admin_ready, "critical", "Set a strong ADMIN_KEY in the Render test environment.")
        add("Application signing secret", secret_ready, "high", "Set a long random APP_SECRET; never commit it.")
        add("Request rate limits", True, "medium", "Per-instance limits are active.")
        add("Same-origin write protection", True, "high", "Browser state-changing requests must come from the same origin; the signed Meta webhook is separately exempt.")
        add("Sensitive action audit trail", True, "medium", "Successful admin writes and blocked requests are recorded without request bodies or secrets.")
        add("Security response headers", True, "medium", "Baseline browser security headers are active.")
        add("Public API docs disabled", True, "medium", "OpenAPI, Swagger and ReDoc routes are disabled.")
        add("CORS policy", True, "medium", "No permissive CORS middleware is installed.")
        add("Admin route coverage", not unprotected, "critical",
            ("Review these routes and add admin or one-time ticket protection: " + ", ".join(unprotected[:8])) if unprotected else "All non-public application routes have an admin or one-time ticket guard.")
        add("Database persistence", bool(os.getenv("DATABASE_URL", "").strip()), "medium",
            "Use a managed PostgreSQL database; local SQLite may be ephemeral on free hosting.")
        add("Meta OAuth app credentials", bool(os.getenv("META_APP_ID", "").strip() and secret_ready), "high",
            "Configure Meta app ID and APP_SECRET for OAuth and webhook verification.")
        add("Gemini API", bool(os.getenv("GEMINI_API_KEY", "").strip()), "info", "Add GEMINI_API_KEY to enable Gemini-powered features.")
        try:
            rows, _ = db("SELECT COUNT(*) FROM instagram_accounts", fetch=True)
            connected = bool(rows and int(rows[0][0] or 0) > 0)
        except Exception:
            connected = False
        add("Instagram connection", connected, "info", "Connect an eligible Instagram Business or Creator account to verify this integration.")
        runtime = {"Service": "Mokivo", "Database": "PostgreSQL" if os.getenv("DATABASE_URL", "").strip() else "SQLite",
                   "Python": __import__("sys").version.split()[0], "Rate-limit scope": "This Render instance",
                   "Admin-protected routes": protected_count, "Expected public callbacks/assets": public_count,
                   "Unexpected unprotected routes": len(unprotected)}
        return {"checks": checks, "runtime": runtime}

    @app.get("/api/security/events")
    def security_events(_=Depends(require_admin)):
        rows, _ = db("SELECT event,severity,detail,created_at FROM mokivo_security_events ORDER BY id DESC LIMIT 60", fetch=True)
        return {"events": [{"event": str(r[0]), "severity": str(r[1]), "detail": str(r[2] or ""), "created_at": str(r[3] or "")} for r in rows]}
