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
    db("CREATE TABLE IF NOT EXISTS logs (comment_id TEXT PRIMARY KEY, username TEXT, text TEXT, status TEXT, at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    db("CREATE TABLE IF NOT EXISTS campaigns (id " + ("SERIAL" if DATABASE_URL else "INTEGER") + " PRIMARY KEY, keyword TEXT UNIQUE NOT NULL, message TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1)")
    db("CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
    for keyword, message in DEFAULT_CAMPAIGNS:
        db("INSERT INTO campaigns(keyword,message,active) VALUES(?,?,1) ON CONFLICT(keyword) DO NOTHING", (keyword, message))
    db("INSERT INTO settings(name,value) VALUES(?,?) ON CONFLICT(name) DO NOTHING", ("paused", "0"))
    db("INSERT INTO settings(name,value) VALUES(?,?) ON CONFLICT(name) DO NOTHING", ("public_replies", "0"))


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
    rows, _ = db("SELECT keyword,message FROM campaigns WHERE active=1", fetch=True)
    matched = next(((keyword, message) for keyword, message in rows if re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", comment_text, re.I)), None)
    if not matched:
        return
    keyword, message = matched
    _, inserted = db("INSERT INTO logs(comment_id,username,text,status) VALUES(?,?,?,?) ON CONFLICT(comment_id) DO NOTHING", (comment_id, user.get("username", "?"), comment_text, "sending"))
    if inserted == 0:
        return
    try:
        response = httpx.post(f"{API}/{account_id}/messages", headers=AUTH, timeout=20,
                              json={"recipient": {"comment_id": comment_id}, "message": {"text": message}})
        status = "sent" if response.is_success else f"failed: {response.text[:250]}"
    except httpx.HTTPError as exc:
        status = f"failed: {type(exc).__name__}"
    db("UPDATE logs SET status=? WHERE comment_id=?", (status, comment_id))
    if setting("public_replies") == "1":
        try:
            public = httpx.post(f"{API}/{comment_id}/replies", headers=AUTH, timeout=20, data={"message": "I've sent you a DM! Please check your inbox. 👋"})
            if not public.is_success:
                db("UPDATE logs SET status=? WHERE comment_id=?", (status + " | public reply failed", comment_id))
        except httpx.HTTPError:
            db("UPDATE logs SET status=? WHERE comment_id=?", (status + " | public reply failed", comment_id))


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, _: bool = Depends(require_admin)):
    campaigns, _ = db("SELECT id,keyword,message,active FROM campaigns ORDER BY id", fetch=True)
    notice_key = request.query_params.get("notice", "")
    notices = {
        "saved": ("Changes saved successfully.", "success"),
        "not_found": ("That campaign could not be found. Refresh and try again.", "error"),
        "invalid": ("Enter a valid keyword and a message before saving.", "error"),
        "duplicate": ("That keyword is already used by another campaign. Choose a different one.", "error"),
        "error": ("Something went wrong while saving. Check the service logs.", "error"),
        "added": ("Campaign added successfully.", "success"),
        "deleted": ("Campaign deleted.", "success"),
        "toggled": ("Campaign status updated.", "success"),
    }
    notice_text, notice_type = notices.get(notice_key, ("", ""))
    notice_html = (
        f'<div class="notice {notice_type}" role="status"><span class="notice-icon">{"✓" if notice_type == "success" else "!"}</span><span>{html.escape(notice_text)}</span><button class="notice-close" type="button" aria-label="Dismiss message" onclick="this.parentElement.remove()">×</button></div>'
        if notice_text else ""
    )
    logs, _ = db("SELECT at,username,text,status FROM logs ORDER BY at DESC LIMIT 30", fetch=True)
    paused = setting("paused") == "1"
    public = setting("public_replies") == "1"
    active_count = sum(1 for row in campaigns if row[3])
    cards = "".join(
        f'''<article class="campaign {'campaign-disabled' if not row[3] else ''}">
        <div class="campaign-head"><div><div class="eyebrow">AUTOMATION CAMPAIGN</div><h3>{html.escape(str(row[1]))}</h3></div><span class="pill {'on' if row[3] else 'off'}"><span class="dot"></span>{'Active' if row[3] else 'Disabled'}</span></div>
        <form method="post" action="/campaign/save" class="campaign-form"><input type="hidden" name="id" value="{row[0]}">
        <div class="field"><label for="keyword-{row[0]}">Comment keyword</label><input id="keyword-{row[0]}" name="keyword" value="{html.escape(str(row[1]), quote=True)}" required maxlength="40" autocomplete="off"><small>When someone comments this word on your post, this campaign can trigger.</small></div>
        <div class="field"><label for="message-{row[0]}">Automatic DM message</label><textarea id="message-{row[0]}" name="message" rows="5" required>{html.escape(str(row[2]))}</textarea><small>This exact message is sent privately to the commenter.</small></div>
        <div class="actions"><button class="primary" type="submit" name="action" value="save"><span class="button-label">Save changes</span><span class="spinner" aria-hidden="true"></span></button><button class="secondary" type="submit" name="action" value="toggle">{'Disable campaign' if row[3] else 'Enable campaign'}</button><button class="danger" type="submit" name="action" value="delete">Delete</button></div></form></article>'''
        for row in campaigns
    )
    log_rows = "".join(
        f"<tr><td>{html.escape(str(r[0]))}</td><td>{html.escape(str(r[1] or ''))}</td><td>{html.escape(str(r[2] or ''))}</td><td><span class=\"log-status {'log-ok' if str(r[3]).lower() == 'sent' else 'log-wait' if str(r[3]).lower() == 'sending' else 'log-fail'}\">{html.escape(str(r[3] or ''))}</span></td></tr>"
        for r in logs
    )
    return f'''<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="theme-color" content="#f6f7fb"><title>Mokivo Space · Automation</title>
    <style>
    :root{{--ink:#171923;--muted:#747887;--line:#e8eaf0;--paper:#fff;--bg:#f6f7fb;--accent:#6857e8;--accent-dark:#5141cf;--green:#16834b;--red:#b83c43}}
    *{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}button,input,textarea{{font:inherit}}button{{cursor:pointer;transition:transform .16s ease,box-shadow .16s ease,background .16s ease}}button:active{{transform:scale(.98)}}button:focus-visible,input:focus-visible,textarea:focus-visible{{outline:3px solid #b9b2ff;outline-offset:2px}}
    .wrap{{max-width:940px;margin:auto;padding:25px 16px 55px}}header{{display:flex;justify-content:space-between;align-items:center;gap:14px;margin-bottom:20px;animation:rise .45s ease both}}.brand{{display:flex;align-items:center;gap:12px}}.brand-mark{{width:42px;height:42px;border-radius:14px;background:linear-gradient(135deg,#7868f2,#4c3cc8);color:white;display:grid;place-items:center;font-weight:850;font-size:18px;box-shadow:0 7px 18px #6857e833}}h1{{font-size:23px;line-height:1.15;margin:0;letter-spacing:-.5px}}.muted{{color:var(--muted);font-size:13px}}.status{{display:inline-flex;align-items:center;gap:8px;padding:8px 12px;border-radius:999px;background:{'#e8f7ee' if not paused else '#fff1e9'};color:{'#176b3c' if not paused else '#a34a20'};font-weight:750;font-size:13px;white-space:nowrap}}.status-dot{{width:8px;height:8px;border-radius:50%;background:{'#20a45d' if not paused else '#df824d'};box-shadow:0 0 0 4px {'#20a45d22' if not paused else '#df824d22'}}}
    .notice{{display:flex;align-items:center;gap:10px;padding:13px 15px;border-radius:13px;margin:0 0 16px;font-weight:650;animation:notice-in .28s ease both}}.notice.success{{background:#e9f8ef;color:#176b3c;border:1px solid #ccebd8}}.notice.error{{background:#fff0f0;color:#a32e36;border:1px solid #f4d4d6}}.notice-icon{{width:23px;height:23px;border-radius:50%;display:grid;place-items:center;background:#ffffffaa;flex:none}}.notice-close{{margin-left:auto;border:0;background:transparent;color:inherit;font-size:22px;padding:0 4px}}
    .overview{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:18px 0}}.stat{{background:var(--paper);border:1px solid var(--line);border-radius:15px;padding:15px 16px;box-shadow:0 3px 12px #20243a05;animation:rise .45s ease both}}.stat:nth-child(2){{animation-delay:.06s}}.stat:nth-child(3){{animation-delay:.12s}}.stat-label{{font-size:12px;color:var(--muted);font-weight:650}}.stat-value{{font-size:24px;font-weight:800;letter-spacing:-.6px;margin-top:2px}}
    .panel,.campaign{{background:var(--paper);border:1px solid var(--line);border-radius:17px;padding:18px;margin:13px 0;box-shadow:0 4px 18px #20243a06}}.controls-title{{font-size:15px;font-weight:800;margin:0 0 12px}}.control-row{{display:flex;gap:10px;flex-wrap:wrap}}.control-form{{margin:0}}.control-help{{margin:12px 0 0;color:var(--muted);font-size:13px}}.section-heading{{display:flex;align-items:end;justify-content:space-between;gap:10px;margin:28px 2px 10px}}h2{{font-size:19px;letter-spacing:-.3px;margin:0}}.section-hint{{font-size:12px;color:var(--muted)}}
    .campaign{{animation:rise .4s ease both;transition:border-color .2s ease,box-shadow .2s ease}}.campaign:focus-within{{border-color:#c8c1ff;box-shadow:0 8px 25px #6857e810}}.campaign-disabled{{background:#fcfcfd}}.campaign-head{{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:14px}}.eyebrow{{font-size:10px;letter-spacing:1.1px;color:#8b8d9b;font-weight:800}}h3{{font-size:18px;margin:1px 0 0;letter-spacing:-.3px}}.pill{{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:750;border-radius:999px;padding:6px 10px;white-space:nowrap}}.pill.on{{background:#e8f7ee;color:#176b3c}}.pill.off{{background:#f0f1f4;color:#666b78}}.dot{{width:6px;height:6px;border-radius:50%;background:currentColor}}
    .field{{margin:13px 0}}label{{display:block;font-size:13px;font-weight:750;margin:0 0 6px}}input,textarea{{width:100%;border:1px solid #dfe2e9;border-radius:11px;padding:12px 13px;background:#fff;color:var(--ink);font-size:15px;transition:border-color .18s ease,box-shadow .18s ease}}input:focus,textarea:focus{{border-color:#887cf0;box-shadow:0 0 0 3px #887cf01a;outline:0}}textarea{{resize:vertical;min-height:125px;line-height:1.5}}small{{display:block;color:var(--muted);font-size:11px;margin-top:5px}}
    .actions{{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin-top:15px}}.actions button,.control-row button{{border:0;border-radius:10px;padding:11px 14px;font-weight:750;font-size:13px;min-height:42px}}.primary{{background:var(--ink);color:white;box-shadow:0 3px 8px #17192318}}.primary:hover{{background:#303342;box-shadow:0 5px 13px #17192320}}.secondary{{background:#eff0f5;color:#303342}}.secondary:hover{{background:#e4e6ee}}.danger{{background:#fff0f0;color:#ae343b}}.danger:hover{{background:#ffe3e4}}button:disabled{{opacity:.7;cursor:wait}}.spinner{{display:none;width:14px;height:14px;border:2px solid #ffffff70;border-top-color:#fff;border-radius:50%;margin-left:7px;vertical-align:-2px;animation:spin .7s linear infinite}}button.is-loading .spinner{{display:inline-block}}button.is-loading .button-label{{opacity:.9}}
    .add-card{{border:1px dashed #c9cbd7;background:#fbfbfe}}.add-card summary{{font-weight:800;cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center}}.add-card summary::-webkit-details-marker{{display:none}}.add-card summary:after{{content:'+';font-size:22px;color:var(--accent)}}.add-card[open] summary:after{{content:'−'}}.add-card form{{margin-top:12px}}
    .tablewrap{{overflow-x:auto;padding:0}}table{{border-collapse:collapse;width:100%;min-width:580px;font-size:12px}}th{{background:#fafafe;color:#737789;font-weight:750}}td,th{{text-align:left;border-bottom:1px solid #eff0f4;padding:11px 12px;vertical-align:top}}tr:last-child td{{border-bottom:0}}.log-status{{display:inline-block;padding:4px 7px;border-radius:7px;font-size:11px;font-weight:750}}.log-ok{{background:#e8f7ee;color:#176b3c}}.log-wait{{background:#fff6df;color:#8b6511}}.log-fail{{background:#fff0f0;color:#a32e36}}.empty{{color:var(--muted);padding:15px}}
    footer{{text-align:center;color:#9295a2;font-size:11px;margin-top:25px}}
    @keyframes rise{{from{{opacity:0;transform:translateY(9px)}}to{{opacity:1;transform:translateY(0)}}}}@keyframes notice-in{{from{{opacity:0;transform:translateY(-6px)}}to{{opacity:1;transform:translateY(0)}}}}@keyframes spin{{to{{transform:rotate(360deg)}}}}
    @media(max-width:560px){{.wrap{{padding:19px 12px 40px}}h1{{font-size:20px}}.brand-mark{{width:38px;height:38px}}.overview{{gap:8px}}.stat{{padding:12px 10px}}.stat-value{{font-size:21px}}.stat-label{{font-size:11px}}.panel,.campaign{{padding:15px;border-radius:15px}}.actions{{display:grid;grid-template-columns:1fr 1fr}}.actions .primary{{grid-column:1/-1}}.actions button{{width:100%}}.section-heading{{align-items:start;flex-direction:column;gap:2px}}}}
    @media(prefers-reduced-motion:reduce){{*,*::before,*::after{{animation-duration:.01ms!important;animation-iteration-count:1!important;scroll-behavior:auto!important;transition-duration:.01ms!important}}}}
    </style></head><body><main class="wrap">
    <header><div class="brand"><div class="brand-mark">M</div><div><h1>Mokivo Space</h1><div class="muted">Instagram automation dashboard</div></div></div><div class="status"><span class="status-dot"></span>{'Paused' if paused else 'Running'}</div></header>
    {notice_html}
    <section class="overview"><div class="stat"><div class="stat-label">Total campaigns</div><div class="stat-value">{len(campaigns)}</div></div><div class="stat"><div class="stat-label">Active campaigns</div><div class="stat-value">{active_count}</div></div><div class="stat"><div class="stat-label">Bot status</div><div class="stat-value" style="font-size:18px;color:{'#a34a20' if paused else '#16834b'}">{'Paused' if paused else 'Running'}</div></div></section>
    <section class="panel"><h2 class="controls-title">Bot controls</h2><div class="control-row"><form class="control-form" method="post" action="/bot/toggle"><button class="{'secondary' if not paused else 'primary'}" type="submit" name="paused" value="{'0' if paused else '1'}">{'Resume bot' if paused else 'Pause bot'}</button></form><form class="control-form" method="post" action="/settings/public"><button class="secondary" type="submit">Public replies: {'ON' if public else 'OFF'}</button></form></div><p class="control-help">Pausing stops automatic DMs. Public replies are optional and post a short comment after the bot attempts a DM.</p></section>
    <div class="section-heading"><h2>Your campaigns</h2><span class="section-hint">Edit the keyword and DM each campaign sends.</span></div>
    {cards or '<p class="empty">No campaigns yet. Add one below.</p>'}
    <details class="campaign add-card"><summary>Add a new campaign</summary><form method="post" action="/campaign/add"><div class="field"><label for="new-keyword">Comment keyword</label><input id="new-keyword" name="keyword" placeholder="e.g. DETAILS" required maxlength="40" autocomplete="off"><small>Choose a short word people can comment on your Instagram post.</small></div><div class="field"><label for="new-message">Automatic DM message</label><textarea id="new-message" name="message" rows="5" placeholder="Write the message people will receive..." required></textarea></div><div class="actions"><button class="primary" type="submit"><span class="button-label">Add campaign</span><span class="spinner" aria-hidden="true"></span></button></div></form></details>
    <div class="section-heading"><h2>Recent activity</h2><span class="section-hint">Latest 30 comment events (UTC).</span></div><section class="panel tablewrap"><table><thead><tr><th>Time (UTC)</th><th>Username</th><th>Comment</th><th>Result</th></tr></thead><tbody>{log_rows or '<tr><td colspan="4" class="empty">No activity yet. New matching comments will appear here.</td></tr>'}</tbody></table></section>
    <footer>Keep your dashboard password and Instagram access token private.</footer></main>
    <script>
    document.querySelectorAll('form').forEach(function(form){{form.addEventListener('submit',function(event){{var button=event.submitter;if(!button)return;if(button.value==='delete'&&!confirm('Delete this campaign? This cannot be undone.')){{event.preventDefault();return;}}button.disabled=true;button.classList.add('is-loading');var label=button.querySelector('.button-label');if(label)label.textContent=button.name==='action'&&button.value==='save'?'Saving…':button.name==='action'&&button.value==='toggle'?'Updating…':'Adding…';}});}});
    </script></body></html>'''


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
