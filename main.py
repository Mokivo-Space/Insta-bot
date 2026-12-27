import hashlib
import hmac
import html
import os
import re
import sqlite3
from typing import Optional

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

TOKEN = os.getenv("ACCESS_TOKEN", "")
APP_SECRET = os.getenv("APP_SECRET", "")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
ADMIN_KEY = os.getenv("ADMIN_KEY", "")
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
API = "https://graph.facebook.com/v26.0"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
app = FastAPI(title="Mokivo Space Instagram Bot")
security = HTTPBasic()

DEFAULT_MESSAGE = """Hey! 👋 Thanks for showing interest in Mokivo Space.

We help businesses build a stronger Instagram presence through content management, profile optimization and social media services.

Are you looking to grow your business's Instagram presence, or just exploring what we offer?

Would love to know! 🤝"""
DEFAULT_CAMPAIGNS = [("PRICE", DEFAULT_MESSAGE), ("LINK", DEFAULT_MESSAGE), ("INFO", DEFAULT_MESSAGE)]

# DATABASE_URL enables PostgreSQL (e.g. Supabase). Without it, SQLite is used.
def _connect():
    if DATABASE_URL:
        import psycopg
        return psycopg.connect(DATABASE_URL, autocommit=True)
    con = sqlite3.connect("bot.db", timeout=20)
    con.execute("PRAGMA journal_mode=WAL")
    return con


def db(sql, args=(), fetch=False):
    con = _connect()
    try:
        if DATABASE_URL:
            sql = sql.replace("?", "%s")
            # Psycopg treats literal percent signs as placeholder escapes.
            # Double the LIKE wildcard for PostgreSQL while keeping SQLite unchanged.
            sql = sql.replace("LIKE 'failed:%'", "LIKE 'failed:%%'")
        cur = con.cursor()
        cur.execute(sql, args)
        if not DATABASE_URL:
            con.commit()
        rows = cur.fetchall() if fetch else []
        count = cur.rowcount
        cur.close()
        return rows, count
    finally:
        con.close()


def init_db():
    db("CREATE TABLE IF NOT EXISTS logs (comment_id TEXT PRIMARY KEY, username TEXT, text TEXT, status TEXT, at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, dm_status TEXT, public_status TEXT)")
    for column in ("dm_status TEXT", "public_status TEXT"):
        try:
            db(f"ALTER TABLE logs ADD COLUMN {column}")
        except Exception as exc:
            if "already exists" not in str(exc).lower() and "duplicate column" not in str(exc).lower():
                raise
    db("CREATE TABLE IF NOT EXISTS campaigns (id " + ("SERIAL" if DATABASE_URL else "INTEGER") + " PRIMARY KEY, keyword TEXT UNIQUE NOT NULL, message TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1)")
    db("CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
    for keyword, message in DEFAULT_CAMPAIGNS:
        db("INSERT INTO campaigns(keyword,message,active) VALUES(?,?,1) ON CONFLICT(keyword) DO NOTHING", (keyword, message))
    defaults = {"paused": "0", "public_replies": "0", "dm_mode": "both", "default_dm": DEFAULT_MESSAGE,
                "public_reply_message": "I've sent you a DM! Please check your inbox. 👋"}
    for name, value in defaults.items():
        db("INSERT INTO settings(name,value) VALUES(?,?) ON CONFLICT(name) DO NOTHING", (name, value))


init_db()


def setting(name, default="0"):
    rows, _ = db("SELECT value FROM settings WHERE name=?", (name,), True)
    return rows[0][0] if rows else default


def set_setting(name, value):
    db("INSERT INTO settings(name,value) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value", (name, str(value)))


def require_admin(credentials: HTTPBasicCredentials = Depends(security)):
    if not ADMIN_KEY or credentials.username != "admin" or not hmac.compare_digest(credentials.password.encode(), ADMIN_KEY.encode()):
        raise HTTPException(status_code=401, detail="Incorrect dashboard password", headers={"WWW-Authenticate": "Basic"})
    return True


def admin_key(key):
    if not ADMIN_KEY or not hmac.compare_digest(key.encode(), ADMIN_KEY.encode()):
        raise HTTPException(403, "Wrong key")


@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return PlainTextResponse("Mokivo Space Instagram bot is running")


@app.get("/health")
def health():
    return {"ok": True, "database": "postgresql" if DATABASE_URL else "sqlite"}


@app.get("/privacy")
def privacy():
    return PlainTextResponse("Privacy policy: this app reads comments on its owner's Instagram posts to send replies. It stores the comment ID, username, comment text and time. Data is not sold or shared. To have your data deleted, send a DM to the account you commented on.")


@app.get("/webhook")
def verify(request: Request):
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and VERIFY_TOKEN and q.get("hub.verify_token") == VERIFY_TOKEN:
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403, "Verification failed")


@app.post("/webhook")
async def webhook(request: Request, tasks: BackgroundTasks):
    body = await request.body()
    good = "sha256=" + hmac.new(APP_SECRET.encode(), body, hashlib.sha256).hexdigest()
    sent = request.headers.get("x-hub-signature-256", "")
    if not APP_SECRET or not hmac.compare_digest(good.encode(), sent.encode()):
        raise HTTPException(403, "Bad signature")
    payload = await request.json()
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") == "comments":
                tasks.add_task(handle, entry.get("id"), change.get("value", {}))
    return {"ok": True}


def handle(account_id, comment):
    comment_id = comment.get("id")
    comment_text = comment.get("text", "")
    user = comment.get("from", {})
    if not comment_id or user.get("id") == account_id or setting("paused") == "1":
        return
    _, inserted = db(
        "INSERT INTO logs(comment_id,username,text,status,dm_status,public_status) VALUES(?,?,?,?,?,?) ON CONFLICT(comment_id) DO NOTHING",
        (comment_id, user.get("username", "?"), comment_text, "processing", "pending", "off"),
    )
    if inserted == 0:
        return
    rows, _ = db("SELECT keyword,message FROM campaigns WHERE active=1 ORDER BY id", fetch=True)
    matched = next(((keyword, message) for keyword, message in rows
                    if re.search(rf"(?<!\\w){re.escape(keyword)}(?!\\w)", comment_text, re.I)), None)
    mode = setting("dm_mode", "both")
    message = matched[1] if matched else (setting("default_dm", DEFAULT_MESSAGE) if mode == "both" else "")
    dm_status = "skipped: no keyword match" if not message else "sending"
    if message:
        try:
            response = httpx.post(f"{API}/{account_id}/messages", headers=AUTH, timeout=20,
                                  json={"recipient": {"comment_id": comment_id}, "message": {"text": message}})
            dm_status = "sent" if response.is_success else f"failed: {response.text[:250]}"
        except httpx.HTTPError as exc:
            dm_status = f"failed: {type(exc).__name__}"
    public_status = "off"
    if setting("public_replies") == "1":
        try:
            public = httpx.post(f"{API}/{comment_id}/replies", headers=AUTH, timeout=20,
                                data={"message": setting("public_reply_message", "I've sent you a DM! Please check your inbox. 👋")})
            public_status = "sent" if public.is_success else f"failed: {public.text[:250]}"
        except httpx.HTTPError as exc:
            public_status = f"failed: {type(exc).__name__}"
    db("UPDATE logs SET status=?,dm_status=?,public_status=? WHERE comment_id=?",
       (f"DM: {dm_status} | Public: {public_status}", dm_status, public_status, comment_id))


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, _: bool = Depends(require_admin)):
    campaigns, _ = db("SELECT id,keyword,message,active FROM campaigns ORDER BY id", fetch=True)
    logs, _ = db("SELECT at,username,text,status,dm_status,public_status FROM logs ORDER BY at DESC LIMIT 100", fetch=True)
    paused = setting("paused") == "1"
    public = setting("public_replies") == "1"
    mode = setting("dm_mode", "both")
    fallback = setting("default_dm", DEFAULT_MESSAGE)
    public_message = setting("public_reply_message", "I've sent you a DM! Please check your inbox. 👋")
    total = db("SELECT COUNT(*) FROM logs", fetch=True)[0][0]
    sent = db("SELECT COUNT(*) FROM logs WHERE dm_status='sent'", fetch=True)[0][0]
    public_sent = db("SELECT COUNT(*) FROM logs WHERE public_status='sent'", fetch=True)[0][0]
    failed = db("SELECT COUNT(*) FROM logs WHERE dm_status LIKE 'failed:%' OR public_status LIKE 'failed:%'", fetch=True)[0][0]
    def esc(v):
        return html.escape(str(v or ""), quote=True)
    cards = "".join(
        f'<article class="card campaign"><div class="row"><div><small>KEYWORD CAMPAIGN</small><h3>{esc(r[1])}</h3></div><span class="pill {"on" if r[3] else "off"}">{"ACTIVE" if r[3] else "DISABLED"}</span></div>'
        f'<form method="post" action="/campaign/save"><input type="hidden" name="id" value="{r[0]}">'
        f'<label>Trigger keyword<input name="keyword" maxlength="40" value="{esc(r[1])}" required></label>'
        f'<label>Automatic DM<textarea name="message" rows="4" required>{html.escape(str(r[2] or ""))}</textarea></label>'
        f'<div class="actions"><button class="primary" name="action" value="save">Save</button><button class="secondary" name="action" value="toggle">{"Disable" if r[3] else "Enable"}</button><button class="danger" name="action" value="delete">Delete</button></div></form></article>'
        for r in campaigns
    )
    log_rows = "".join(
        f'<tr><td>{esc(r[0])}</td><td>@{esc(r[1])}</td><td>{esc(r[2])}</td><td>{esc(r[4] or r[3])}</td><td>{esc(r[5] or "—")}</td></tr>'
        for r in logs
    )
    notice_text = {"saved":"Changes saved successfully.", "toggled":"Setting updated.", "added":"Campaign added.",
                   "deleted":"Campaign deleted.", "invalid":"Please complete all required fields.",
                   "duplicate":"That keyword is already in use.", "not_found":"Campaign not found."}.get(request.query_params.get("notice", ""), "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mokivo Space · Control Center</title>
<style>
:root{{--bg:#f7f8fc;--ink:#191929;--muted:#777b8d;--line:#e9eaf1;--purple:#6655df}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 system-ui,sans-serif}}button,input,textarea{{font:inherit}}button{{cursor:pointer}}.shell{{max-width:1160px;margin:auto;padding:23px 16px 50px}}header{{display:flex;justify-content:space-between;align-items:center;margin-bottom:20px;animation:rise .5s both}}.brand{{display:flex;gap:12px;align-items:center}}.logo{{width:44px;height:44px;border-radius:15px;background:linear-gradient(140deg,#8879ff,#4d3bc6);display:grid;place-items:center;color:white;font-size:20px;font-weight:900;box-shadow:0 8px 22px #6655df40}}h1{{font-size:21px;margin:0}}.muted,small,.hint{{color:var(--muted);font-size:12px}}.status{{background:white;border:1px solid var(--line);border-radius:30px;padding:8px 13px;font-weight:750;font-size:12px}}.layout{{display:grid;grid-template-columns:195px minmax(0,1fr);gap:18px}}aside{{position:sticky;top:15px;align-self:start;background:white;border:1px solid var(--line);border-radius:17px;padding:8px}}.nav{{display:block;width:100%;text-align:left;border:0;background:transparent;padding:12px;border-radius:10px;color:#686c7d;font-weight:750;margin:2px 0}}.nav.active,.nav:hover{{background:#f0efff;color:#5343cf}}.nav span{{display:inline-block;width:25px}}.content{{min-width:0}}.hero{{background:linear-gradient(110deg,#211d42,#5143a5 70%,#7769e4);color:white;padding:23px;border-radius:20px;position:relative;overflow:hidden;animation:rise .5s .05s both}}.hero:after{{content:"";position:absolute;width:230px;height:230px;border:1px solid #ffffff30;border-radius:50%;right:-45px;top:-120px;box-shadow:0 0 0 25px #ffffff0b,0 0 0 52px #ffffff08}}.hero small{{color:#d8d2ff;letter-spacing:1.5px;font-weight:800}}.hero h2{{font-size:25px;margin:5px 0}}.hero p{{margin:0;color:#e4e0ff;max-width:510px}}.stats{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:14px 0 20px}}.stat,.card{{background:white;border:1px solid var(--line);border-radius:16px;box-shadow:0 5px 18px #20204008}}.stat{{padding:14px;animation:rise .5s both}}.stat-label{{font-size:10px;color:var(--muted);font-weight:800}}.stat-value{{font-size:25px;font-weight:850}}.section{{display:none;animation:rise .25s ease}}.section.active{{display:block}}.section-head{{display:flex;justify-content:space-between;align-items:end;margin:22px 0 12px;gap:10px}}h2{{font-size:19px;margin:0}}h3{{font-size:16px;margin:2px 0}}.card{{padding:18px;margin-bottom:13px}}.row{{display:flex;justify-content:space-between;align-items:center;gap:14px}}.row+.row{{border-top:1px solid var(--line);padding-top:14px;margin-top:14px}}.row-title{{font-weight:800}}.row-desc{{font-size:12px;color:var(--muted);margin-top:3px}}.switch-form{{margin:0}}.switch{{width:49px;height:28px;border:0;border-radius:30px;padding:3px;background:#d8dae4;transition:.22s}}.switch:after{{content:"";display:block;width:22px;height:22px;background:white;border-radius:50%;box-shadow:0 1px 4px #0002;transition:.22s}}.switch.on{{background:var(--purple)}}.switch.on:after{{transform:translateX(21px)}}label{{display:block;font-size:12px;font-weight:750;margin:13px 0 6px}}input,textarea{{display:block;width:100%;border:1px solid #dfe1e9;border-radius:10px;padding:11px;margin-top:5px;background:white;color:var(--ink);outline:0}}input:focus,textarea:focus{{border-color:#8174ed;box-shadow:0 0 0 3px #8174ed20}}textarea{{resize:vertical;line-height:1.5;min-height:110px}}button.primary,button.secondary,button.danger{{border:0;border-radius:9px;padding:10px 13px;font-size:12px;font-weight:800}}.primary{{background:var(--purple);color:white}}.secondary{{background:#eff0f5;color:#45485a}}.danger{{background:#fff0f1;color:#b23d4a}}.actions{{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}}.pill{{font-size:10px;padding:5px 9px;border-radius:20px;font-weight:850}}.pill.on{{background:#e7f8ef;color:#16804e}}.pill.off{{background:#f0f1f5;color:#777}}.campaign-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}.campaign{{margin:0}}.mode{{display:flex;gap:14px;flex-wrap:wrap;margin:12px 0}}.mode label{{display:flex;align-items:center;gap:7px;margin:0}}.mode input{{width:auto;margin:0;accent-color:var(--purple)}}.table-wrap{{overflow:auto;padding:0}}table{{border-collapse:collapse;width:100%;min-width:650px;font-size:11px}}th,td{{padding:11px;text-align:left;border-bottom:1px solid #eff0f4;vertical-align:top;overflow-wrap:anywhere}}th{{background:#fafaff;color:var(--muted)}}.notice{{background:#e8f8ef;color:#176b43;border:1px solid #c8ecd8;padding:11px 14px;border-radius:11px;margin-bottom:12px;font-weight:750}}@keyframes rise{{from{{opacity:0;transform:translateY(9px)}}to{{opacity:1;transform:translateY(0)}}}}@media(max-width:760px){{.shell{{padding:16px 11px 40px}}.layout{{grid-template-columns:1fr;gap:11px}}aside{{position:static;display:flex;overflow:auto;gap:3px;padding:5px}}.nav{{white-space:nowrap;width:auto;padding:10px}}.stats{{grid-template-columns:repeat(2,1fr)}}.campaign-grid{{grid-template-columns:1fr}}.hero h2{{font-size:22px}}}}@media(prefers-reduced-motion:reduce){{*,*:before,*:after{{animation-duration:.01ms!important;transition-duration:.01ms!important}}}}
</style></head><body><div class="shell"><header><div class="brand"><div class="logo">M</div><div><h1>Mokivo Space</h1><div class="muted">Instagram automation · Control center</div></div></div><div class="status">● {'Paused' if paused else 'System running'}</div></header>
{f'<div class="notice">{esc(notice_text)}</div>' if notice_text else ''}
<div class="layout"><aside><button class="nav active" data-tab="overview"><span>◫</span>Overview</button><button class="nav" data-tab="dm"><span>✉</span>DM automation</button><button class="nav" data-tab="campaigns"><span>⌘</span>Campaigns</button><button class="nav" data-tab="public"><span>↗</span>Public replies</button><button class="nav" data-tab="analytics"><span>▥</span>Analytics</button><button class="nav" data-tab="activity"><span>◷</span>Activity logs</button></aside><main class="content">
<div class="hero"><small>MOKIVO SPACE / AUTOMATION</small><h2>Your Instagram, on autopilot.</h2><p>Manage comment-to-DM campaigns, public replies and automation activity.</p></div>
<div class="stats"><div class="stat"><div class="stat-label">COMMENTS TRACKED</div><div class="stat-value">{total}</div></div><div class="stat"><div class="stat-label">DMs SENT</div><div class="stat-value">{sent}</div></div><div class="stat"><div class="stat-label">PUBLIC REPLIES</div><div class="stat-value">{public_sent}</div></div><div class="stat"><div class="stat-label">FAILED ACTIONS</div><div class="stat-value">{failed}</div></div></div>
<section id="overview" class="section active"><div class="section-head"><h2>Quick controls</h2><span class="hint">Changes save instantly</span></div><div class="card"><div class="row"><div><div class="row-title">Automation master switch</div><div class="row-desc">Pause all comment automation without deleting campaigns.</div></div><form class="switch-form" method="post" action="/bot/toggle"><button class="switch {'on' if not paused else ''}" aria-label="Toggle bot" name="paused" value="{'1' if not paused else '0'}"></button></form></div><div class="row"><div><div class="row-title">Public replies</div><div class="row-desc">Optional public response alongside the DM flow.</div></div><form class="switch-form" method="post" action="/settings/public"><button class="switch {'on' if public else ''}" aria-label="Toggle public replies"></button></form></div></div></section>
<section id="dm" class="section"><div class="section-head"><h2>DM automation</h2><span class="hint">Keyword + fallback</span></div><div class="card"><div class="row-title">Choose how DMs are sent</div><div class="hint">Keyword campaign messages take priority. Unmatched comments get your custom fallback DM when Both is selected.</div><form method="post" action="/settings/dm"><div class="mode"><label><input type="radio" name="dm_mode" value="both" {'checked' if mode == 'both' else ''}>Both</label><label><input type="radio" name="dm_mode" value="keywords" {'checked' if mode == 'keywords' else ''}>Keywords only</label></div><label>Custom fallback DM<textarea name="default_dm" required>{html.escape(fallback)}</textarea></label><button class="primary">Save DM settings</button></form></div></section>
<section id="campaigns" class="section"><div class="section-head"><h2>Keyword campaigns</h2><span class="hint">{len(campaigns)} configured</span></div><div class="campaign-grid">{cards or '<div class="card">No campaigns yet.</div>'}</div><details class="card" style="margin-top:12px"><summary style="font-weight:800;cursor:pointer">＋ Add a campaign</summary><form method="post" action="/campaign/add"><label>Keyword<input name="keyword" maxlength="40" placeholder="e.g. DETAILS" required></label><label>DM message<textarea name="message" required placeholder="Write the message..."></textarea></label><button class="primary">Create campaign</button></form></details></section>
<section id="public" class="section"><div class="section-head"><h2>Public replies</h2><span class="hint">Optional feature</span></div><div class="card"><div class="row"><div><div class="row-title">Enable public replies</div><div class="row-desc">Independent of DM automation. Meta permissions and reply limits apply.</div></div><form class="switch-form" method="post" action="/settings/public"><button class="switch {'on' if public else ''}" aria-label="Toggle public replies"></button></form></div><form method="post" action="/settings/public-message"><label>Public reply text<textarea name="public_reply_message" required>{html.escape(public_message)}</textarea></label><button class="primary">Save public reply</button></form></div></section>
<section id="analytics" class="section"><div class="section-head"><h2>Analytics</h2><span class="hint">Lifetime bot activity</span></div><div class="card"><b>What these numbers mean</b><p class="hint">Counts come from webhook comments recorded by Mokivo Space: comments tracked, successful DMs, successful public replies and failed actions. Post views, reach, likes and follower growth need a separate Instagram Insights API integration; this bot does not currently collect them.</p></div></section>
<section id="activity" class="section"><div class="section-head"><h2>Activity logs</h2><span class="hint">Latest 100 comments · UTC</span></div><div class="card table-wrap"><table><thead><tr><th>Time</th><th>Account</th><th>Comment</th><th>DM result</th><th>Public result</th></tr></thead><tbody>{log_rows or '<tr><td colspan="5">No activity yet.</td></tr>'}</tbody></table></div></section>
</main></div></div>
<script>const navs=[...document.querySelectorAll('.nav')],secs=[...document.querySelectorAll('.section')];navs.forEach(n=>n.addEventListener('click',()=>{{navs.forEach(x=>x.classList.toggle('active',x===n));secs.forEach(x=>x.classList.toggle('active',x.id===n.dataset.tab));}}));document.querySelectorAll('form').forEach(f=>f.addEventListener('submit',e=>{{const b=e.submitter;if(b&&b.name==='action'&&b.value==='delete'&&!confirm('Delete this campaign?'))e.preventDefault();}}));</script></main></body></html>"""


async def form_data(request: Request):
    return dict(await request.form())


@app.post("/bot/toggle")
async def bot_toggle(request: Request, _: bool = Depends(require_admin)):
    form = await form_data(request)
    set_setting("paused", "1" if form.get("paused") == "1" else "0")
    return RedirectResponse("/dashboard?notice=toggled", status_code=303)


@app.post("/settings/public")
def public_toggle(_: bool = Depends(require_admin)):
    set_setting("public_replies", "0" if setting("public_replies") == "1" else "1")
    return RedirectResponse("/dashboard?notice=toggled", status_code=303)


@app.post("/settings/dm")
async def dm_settings(request: Request, _: bool = Depends(require_admin)):
    form = await form_data(request)
    mode = form.get("dm_mode", "both")
    message = form.get("default_dm", "").strip()
    if mode not in ("both", "keywords") or not message:
        return RedirectResponse("/dashboard?notice=invalid", status_code=303)
    set_setting("dm_mode", mode)
    set_setting("default_dm", message)
    return RedirectResponse("/dashboard?notice=saved", status_code=303)


@app.post("/settings/public-message")
async def public_message_settings(request: Request, _: bool = Depends(require_admin)):
    form = await form_data(request)
    message = form.get("public_reply_message", "").strip()
    if not message:
        return RedirectResponse("/dashboard?notice=invalid", status_code=303)
    set_setting("public_reply_message", message)
    return RedirectResponse("/dashboard?notice=saved", status_code=303)


@app.post("/campaign/add")
async def campaign_add(request: Request, _: bool = Depends(require_admin)):
    form = await form_data(request)
    keyword = form.get("keyword", "").strip().upper()
    message = form.get("message", "").strip()
    if not re.fullmatch(r"[A-Z0-9_ -]{1,40}", keyword) or not message:
        raise HTTPException(400, "Use a keyword with letters/numbers/spaces and a non-empty message")
    try:
        db("INSERT INTO campaigns(keyword,message,active) VALUES(?,?,1)", (keyword, message))
    except Exception:
        raise HTTPException(409, "That keyword already exists")
    return RedirectResponse("/dashboard?notice=added", status_code=303)


@app.post("/campaign/save")
async def campaign_save(request: Request, _: bool = Depends(require_admin)):
    form = await form_data(request)
    action = form.get("action", "save")
    try:
        campaign_id = int(form.get("id", "0"))
    except (TypeError, ValueError):
        raise HTTPException(400, "Invalid campaign")

    if action == "toggle":
        rows, _ = db("SELECT active FROM campaigns WHERE id=?", (campaign_id,), True)
        if not rows:
            return RedirectResponse("/dashboard?notice=not_found", status_code=303)
        db("UPDATE campaigns SET active=? WHERE id=?", (0 if rows[0][0] else 1, campaign_id))
        return RedirectResponse("/dashboard?notice=toggled", status_code=303)

    if action == "delete":
        _, count = db("DELETE FROM campaigns WHERE id=?", (campaign_id,))
        if count == 0:
            return RedirectResponse("/dashboard?notice=not_found", status_code=303)
        return RedirectResponse("/dashboard?notice=deleted", status_code=303)

    keyword = form.get("keyword", "").strip().upper()
    message = form.get("message", "").strip()
    if not re.fullmatch(r"[A-Z0-9_ -]{1,40}", keyword) or not message:
        return RedirectResponse("/dashboard?notice=invalid", status_code=303)

    try:
        _, count = db(
            "UPDATE campaigns SET keyword=?,message=? WHERE id=?",
            (keyword, message, campaign_id),
        )
    except Exception as exc:
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
            return RedirectResponse("/dashboard?notice=duplicate", status_code=303)
        raise

    if count == 0:
        return RedirectResponse("/dashboard?notice=not_found", status_code=303)
    return RedirectResponse("/dashboard?notice=saved", status_code=303)


@app.get("/connect")
def connect(key: str = ""):
    admin_key(key)
    found_response = httpx.get(f"{API}/me/assigned_instagram_accounts", headers=AUTH, params={"fields": "id,username"}, timeout=20)
    found_response.raise_for_status()
    found = found_response.json()
    for account in found.get("data", []):
        response = httpx.post(f"{API}/{account['id']}/subscribed_apps", headers=AUTH, data={"subscribed_fields": "comments"}, timeout=20)
        account["subscribe"] = response.json()
    return found


@app.get("/logs", response_class=HTMLResponse)
def logs(key: str = ""):
    admin_key(key)
    rows, _ = db("SELECT at,username,text,status FROM logs ORDER BY at DESC LIMIT 50", fetch=True)
    items = "".join("<p>" + "<br>".join(html.escape(str(v)) for v in row) + "</p><hr>" for row in rows)
    return f'<meta name="viewport" content="width=device-width"><h2>Comment log (UTC)</h2>{items or "No matching comments yet."}'
