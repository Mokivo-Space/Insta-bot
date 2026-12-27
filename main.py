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
def dashboard(_: bool = Depends(require_admin)):
    campaigns, _ = db("SELECT id,keyword,message,active FROM campaigns ORDER BY id", fetch=True)
    logs, _ = db("SELECT at,username,text,status FROM logs ORDER BY at DESC LIMIT 30", fetch=True)
    paused = setting("paused") == "1"
    public = setting("public_replies") == "1"
    cards = "".join(
        f'''<article class="campaign"><div class="top"><strong>{html.escape(str(row[1]))}</strong><span class="pill {'on' if row[3] else 'off'}">{'Active' if row[3] else 'Disabled'}</span></div>
        <form method="post" action="/campaign/save"><input type="hidden" name="id" value="{row[0]}">
        <label>Keyword</label><input name="keyword" value="{html.escape(str(row[1]), quote=True)}" required>
        <label>DM message</label><textarea name="message" rows="5" required>{html.escape(str(row[2]))}</textarea>
        <div class="actions"><button name="action" value="save">Save changes</button><button class="secondary" name="action" value="toggle">{'Disable' if row[3] else 'Enable'}</button><button class="danger" name="action" value="delete" onclick="return confirm('Delete this campaign?')">Delete</button></div></form></article>'''
        for row in campaigns
    )
    log_rows = "".join(f"<tr><td>{html.escape(str(r[0]))}</td><td>{html.escape(str(r[1] or ''))}</td><td>{html.escape(str(r[2] or ''))}</td><td>{html.escape(str(r[3] or ''))}</td></tr>" for r in logs)
    return f'''<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Mokivo Bot</title>
    <style>
    *{{box-sizing:border-box}}body{{margin:0;background:#f5f6f8;color:#17191d;font:15px system-ui,-apple-system,sans-serif}}.wrap{{max-width:900px;margin:auto;padding:22px 15px 50px}}header{{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}}h1{{font-size:25px;margin:0}}h2{{font-size:19px;margin:28px 0 12px}}.muted{{color:#666;font-size:13px}}.status{{padding:9px 13px;border-radius:10px;background:{'#e5f7ec' if not paused else '#fff0e9'};color:{'#176b39' if not paused else '#a43c17'};font-weight:700}}.panel,.campaign{{background:white;border:1px solid #e5e7eb;border-radius:15px;padding:16px;margin:12px 0}}.row{{display:flex;gap:10px;align-items:center;flex-wrap:wrap}}button{{border:0;border-radius:9px;padding:11px 14px;background:#17191d;color:white;font-weight:650;font-size:14px}}button.secondary{{background:#e9ebef;color:#17191d}}button.danger{{background:#fff0f0;color:#a32929}}label{{display:block;font-size:13px;font-weight:650;margin:12px 0 6px}}input,textarea{{width:100%;border:1px solid #d8dbe1;border-radius:9px;padding:11px;font:inherit;background:#fff}}textarea{{resize:vertical}}.top,.actions{{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}}.actions{{justify-content:flex-start;margin-top:12px}}.pill{{font-size:12px;border-radius:99px;padding:5px 9px}}.on{{background:#e5f7ec;color:#176b39}}.off{{background:#eee;color:#555}}.toggle{{display:flex;gap:8px;align-items:center}}.toggle input{{width:auto}}.tablewrap{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;min-width:560px;font-size:13px}}td,th{{text-align:left;border-bottom:1px solid #eee;padding:9px;vertical-align:top}}.empty{{color:#777}}
    </style></head><body><main class="wrap"><header><div><h1>Mokivo Space</h1><div class="muted">Instagram automation dashboard</div></div><div class="status">{'Paused' if paused else 'Running'}</div></header>
    <section class="panel"><div class="row"><form method="post" action="/bot/toggle"><button class="{'secondary' if not paused else ''}" name="paused" value="{'0' if paused else '1'}">{'Resume bot' if paused else 'Pause bot'}</button></form>
    <form method="post" action="/settings/public"><button class="{'secondary' if not public else ''}">Public replies: {'ON' if public else 'OFF'}</button></form></div><p class="muted">Public replies are optional. When enabled, the bot posts a short public response after attempting the DM.</p></section>
    <h2>Campaigns</h2>{cards or '<p class="empty">No campaigns yet.</p>'}
    <section class="campaign"><h3 style="margin-top:0">Add campaign</h3><form method="post" action="/campaign/add"><label>Keyword</label><input name="keyword" placeholder="e.g. DETAILS" required maxlength="40"><label>DM message</label><textarea name="message" rows="5" placeholder="Write the message people will receive..." required></textarea><div class="actions"><button>Add campaign</button></div></form></section>
    <h2>Recent activity</h2><section class="panel tablewrap"><table><thead><tr><th>Time (UTC)</th><th>Username</th><th>Comment</th><th>Status</th></tr></thead><tbody>{log_rows or '<tr><td colspan="4" class="empty">No activity yet.</td></tr>'}</tbody></table></section>
    <p class="muted">Dashboard access is protected by your Render ADMIN_KEY. Keep it private.</p></main></body></html>'''


async def form_data(request: Request):
    return dict(await request.form())


@app.post("/bot/toggle")
async def bot_toggle(request: Request, _: bool = Depends(require_admin)):
    form = await form_data(request)
    set_setting("paused", "1" if form.get("paused") == "1" else "0")
    return RedirectResponse("/dashboard", status_code=303)


@app.post("/settings/public")
def public_toggle(_: bool = Depends(require_admin)):
    set_setting("public_replies", "0" if setting("public_replies") == "1" else "1")
    return RedirectResponse("/dashboard", status_code=303)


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
    return RedirectResponse("/dashboard", status_code=303)


@app.post("/campaign/save")
async def campaign_save(request: Request, _: bool = Depends(require_admin)):
    form = await form_data(request)
    action = form.get("action")
    try:
        campaign_id = int(form.get("id", "0"))
    except ValueError:
        raise HTTPException(400, "Invalid campaign")
    if action == "toggle":
        rows, _ = db("SELECT active FROM campaigns WHERE id=?", (campaign_id,), True)
        if rows:
            db("UPDATE campaigns SET active=? WHERE id=?", (0 if rows[0][0] else 1, campaign_id))
    elif action == "delete":
        db("DELETE FROM campaigns WHERE id=?", (campaign_id,))
    else:
        keyword = form.get("keyword", "").strip().upper()
        message = form.get("message", "").strip()
        if not re.fullmatch(r"[A-Z0-9_ -]{1,40}", keyword) or not message:
            raise HTTPException(400, "Invalid keyword or empty message")
        db("UPDATE campaigns SET keyword=?,message=? WHERE id=?", (keyword, message, campaign_id))
    return RedirectResponse("/dashboard", status_code=303)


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
