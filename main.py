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
    db("CREATE TABLE IF NOT EXISTS post_controls (post_id TEXT PRIMARY KEY, account_id TEXT NOT NULL, caption TEXT, media_type TEXT, thumbnail_url TEXT, media_url TEXT, permalink TEXT, published_at TEXT, enabled INTEGER NOT NULL DEFAULT 1, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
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
    media = comment.get("media", {}) or {}
    media_id = str(media.get("id", "")).strip()
    if media_id:
        post_rows, _ = db("SELECT enabled FROM post_controls WHERE post_id=?", (media_id,), True)
        if post_rows and int(post_rows[0][0]) == 0:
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
    total = db("SELECT COUNT(*) FROM logs", fetch=True)[0][0][0]
    sent = db("SELECT COUNT(*) FROM logs WHERE dm_status='sent'", fetch=True)[0][0][0]
    public_sent = db("SELECT COUNT(*) FROM logs WHERE public_status='sent'", fetch=True)[0][0][0]
    failed = db("SELECT COUNT(*) FROM logs WHERE dm_status LIKE 'failed:%' OR public_status LIKE 'failed:%'", fetch=True)[0][0][0]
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
    denominator = max(total, 1)
    analytics_items = [("Comments tracked", total, "#9b8cff"), ("DMs sent", sent, "#67d8e8"),
                       ("Public replies", public_sent, "#5ce0a0"), ("Failed actions", failed, "#ff7189")]
    analytics_rows = "".join(
        f'<div class="metric-row"><div class="metric-top"><span>{label}</span><b>{value:,}</b></div>'
        f'<div class="metric-track"><span style="--metric:{min(100, round(value / denominator * 100))}%;--metric-color:{color}"></span></div></div>'
        for label, value, color in analytics_items
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mokivo Space · Control Center</title>
<style>
:root{{--bg:#080912;--panel:#111322;--panel2:#171a2d;--ink:#f4f4ff;--muted:#9296b1;--line:#272a42;--purple:#8b7cff;--cyan:#64d9e8;--green:#5ce0a0;--red:#ff7189;--shadow:0 18px 55px #0005}}
*{{box-sizing:border-box}}
html{{scroll-behavior:smooth}}
body{{margin:0;min-height:100vh;background:radial-gradient(ellipse at 12% 0%,#28205b66 0,transparent 34%),radial-gradient(ellipse at 90% 18%,#123c4a55 0,transparent 28%),var(--bg);color:var(--ink);font:14px/1.55 Inter,ui-sans-serif,system-ui,-apple-system,sans-serif}}
body:before{{content:"";position:fixed;inset:0;pointer-events:none;opacity:.16;background-image:linear-gradient(#ffffff08 1px,transparent 1px),linear-gradient(90deg,#ffffff08 1px,transparent 1px);background-size:42px 42px;mask-image:linear-gradient(to bottom,#000,transparent 85%)}}
button,input,textarea{{font:inherit}}button{{cursor:pointer}}
.shell{{max-width:1320px;margin:auto;padding:28px 22px 60px;position:relative}}
header{{display:flex;justify-content:space-between;align-items:center;margin-bottom:24px;animation:fade-up .55s both}}
.brand{{display:flex;gap:13px;align-items:center}}
.logo{{width:48px;height:48px;border-radius:16px;background:linear-gradient(145deg,#a99cff,#6652e8 65%,#3e32a8);display:grid;place-items:center;color:white;font-size:22px;font-weight:950;box-shadow:0 8px 35px #7765ff55;position:relative;isolation:isolate}}
.logo:after{{content:"";position:absolute;inset:-4px;border:1px solid #9d8dff66;border-radius:19px;animation:logo-pulse 3s ease-in-out infinite;z-index:-1}}
h1{{font-size:20px;letter-spacing:-.5px;margin:0;font-weight:850}}.muted,small,.hint{{color:var(--muted);font-size:12px}}
.status{{display:flex;align-items:center;gap:9px;background:#121629;border:1px solid #303653;border-radius:30px;padding:9px 14px;font-weight:750;font-size:12px;color:#dce3ff}}
.status:before{{content:"";width:8px;height:8px;border-radius:50%;background:var(--green);box-shadow:0 0 0 0 #5ce0a088;animation:status-pulse 2s infinite}}
.layout{{display:grid;grid-template-columns:218px minmax(0,1fr);gap:20px;align-items:start}}
aside{{position:sticky;top:16px;background:#101322d9;backdrop-filter:blur(18px);border:1px solid var(--line);border-radius:20px;padding:10px;box-shadow:var(--shadow)}}
.nav{{display:flex;align-items:center;gap:11px;width:100%;text-align:left;border:1px solid transparent;background:transparent;padding:12px 13px;border-radius:12px;color:#a7abc4;font-weight:750;margin:3px 0;transition:background .2s,color .2s,border-color .2s,transform .2s}}
.nav span{{display:grid;place-items:center;width:25px;height:25px;border-radius:8px;background:#20243b;color:#a99cff;font-size:15px}}
.nav.active,.nav:hover{{background:linear-gradient(100deg,#7665ff25,#49cbd410);border-color:#7665ff44;color:#fff;transform:translateX(2px)}}.nav.active span{{background:#7665ff30;color:#c4bcff}}
.content{{min-width:0}}
.hero{{background:linear-gradient(115deg,#211c48 0%,#40358e 55%,#176071 125%);border:1px solid #8275ed55;color:white;padding:28px 30px;border-radius:24px;position:relative;overflow:hidden;box-shadow:0 20px 65px #352a8a35;animation:fade-up .55s .06s both}}
.hero:before{{content:"";position:absolute;width:330px;height:330px;border:1px solid #ffffff25;border-radius:50%;right:-60px;top:-205px;box-shadow:0 0 0 28px #ffffff09,0 0 0 58px #ffffff07,0 0 0 90px #ffffff05;animation:orbit 22s linear infinite}}
.hero:after{{content:"✦";position:absolute;right:15%;bottom:12%;font-size:38px;color:#ffffff55;animation:float 5s ease-in-out infinite}}
.hero small{{color:#d5d0ff;letter-spacing:2px;font-weight:850}}.hero h2{{font-size:clamp(24px,3vw,34px);letter-spacing:-1px;margin:7px 0 4px}}.hero p{{margin:0;color:#e2dfff;max-width:560px}}
.stats{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:16px 0 23px}}
.stat,.card{{background:linear-gradient(145deg,#15182aee,#101322ee);border:1px solid var(--line);border-radius:18px;box-shadow:0 8px 30px #0002}}
.stat{{padding:17px;position:relative;overflow:hidden;animation:fade-up .55s both;transition:transform .22s,border-color .22s,box-shadow .22s}}
.stat:nth-child(2){{animation-delay:.06s}}.stat:nth-child(3){{animation-delay:.12s}}.stat:nth-child(4){{animation-delay:.18s}}
.stat:hover{{transform:translateY(-4px);border-color:#7665ff77;box-shadow:0 14px 36px #0004}}
.stat:after{{content:"";position:absolute;width:75px;height:75px;border-radius:50%;right:-30px;top:-35px;background:#8b7cff18;filter:blur(2px)}}
.stat-label{{font-size:10px;color:#9ca2c0;font-weight:850;letter-spacing:1px}}.stat-value{{font-size:29px;font-weight:900;letter-spacing:-1px;margin-top:4px;font-variant-numeric:tabular-nums}}
.section{{display:none;animation:section-in .28s ease both}}.section.active{{display:block}}
.section-head{{display:flex;justify-content:space-between;align-items:end;margin:22px 0 13px;gap:10px}}h2{{font-size:19px;letter-spacing:-.3px;margin:0}}h3{{font-size:16px;margin:3px 0;color:#f3f2ff}}
.card{{padding:19px;margin-bottom:13px}}.row{{display:flex;justify-content:space-between;align-items:center;gap:14px}}.row+.row{{border-top:1px solid var(--line);padding-top:15px;margin-top:15px}}.row-title{{font-weight:800;color:#f1f0ff}}.row-desc{{font-size:12px;color:var(--muted);margin-top:3px}}
.switch-form{{margin:0}}.switch{{width:51px;height:29px;border:1px solid #41445b;border-radius:30px;padding:3px;background:#292d42;transition:background .22s,border-color .22s;box-shadow:inset 0 1px 3px #0005}}.switch:after{{content:"";display:block;width:21px;height:21px;background:#f7f7ff;border-radius:50%;box-shadow:0 2px 6px #0005;transition:transform .22s cubic-bezier(.2,.8,.2,1)}}.switch.on{{background:#6e5ce5;border-color:#9a8eff}}.switch.on:after{{transform:translateX(21px)}}.switch:focus-visible,button:focus-visible{{outline:2px solid var(--cyan);outline-offset:3px}}
label{{display:block;font-size:12px;font-weight:750;margin:13px 0 6px;color:#c7c9df}}input,textarea{{display:block;width:100%;border:1px solid #343851;border-radius:11px;padding:12px;margin-top:5px;background:#0b0e1b;color:var(--ink);outline:0;transition:border-color .2s,box-shadow .2s}}input:focus,textarea:focus{{border-color:#8b7cff;box-shadow:0 0 0 3px #8174ed25}}textarea{{resize:vertical;line-height:1.55;min-height:110px}}input::placeholder,textarea::placeholder{{color:#626781}}
button.primary,button.secondary,button.danger{{border:1px solid transparent;border-radius:10px;padding:10px 14px;font-size:12px;font-weight:850;transition:transform .18s,filter .18s,box-shadow .18s}}button.primary{{background:linear-gradient(120deg,#8978ff,#6250dc);color:white;box-shadow:0 6px 18px #6e5ce544}}button.secondary{{background:#24283e;color:#d9dbef;border-color:#363b57}}button.danger{{background:#3a202d;color:#ff9bab;border-color:#633044}}button.primary:hover,button.secondary:hover,button.danger:hover{{transform:translateY(-2px);filter:brightness(1.12)}}button.primary:active,button.secondary:active,button.danger:active{{transform:scale(.98)}}
.actions{{display:flex;flex-wrap:wrap;gap:8px;margin-top:13px}}.pill{{font-size:10px;padding:5px 9px;border-radius:20px;font-weight:850;letter-spacing:.5px}}.pill.on{{background:#123b31;color:#72e5b0;border:1px solid #23644e}}.pill.off{{background:#282b3b;color:#a3a6bd;border:1px solid #393d53}}
.campaign-grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}.campaign{{margin:0;transition:transform .22s,border-color .22s}}.campaign:hover{{transform:translateY(-3px);border-color:#6559a8}}
.post-grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}}.post-card{{min-width:0;overflow:hidden;padding:0;transition:transform .2s,border-color .2s}}.post-card:hover{{transform:translateY(-3px);border-color:#7665ff88}}.post-cover{{width:100%;aspect-ratio:4/5;display:block;object-fit:cover;background:linear-gradient(145deg,#29234d,#142d3b)}}.post-cover-wrap{{position:relative;background:#15182a}}.post-type{{position:absolute;left:9px;top:9px;background:#080912d9;border:1px solid #ffffff30;border-radius:20px;padding:4px 8px;font-size:9px;font-weight:850;letter-spacing:.5px}}.post-body{{padding:12px}}.post-caption{{font-size:11px;color:#c8cbe0;line-height:1.45;min-height:32px;overflow-wrap:anywhere}}.post-meta{{font-size:10px;color:var(--muted);margin:8px 0}}.post-controls{{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:10px}}.post-open{{color:#bdb4ff;text-decoration:none;font-size:11px;font-weight:800}}.post-open:hover{{text-decoration:underline}}.post-state{{font-size:10px;font-weight:850}}.loading-pulse{{animation:status-pulse 1.4s ease-in-out infinite}}.post-state.on{{color:var(--green)}}.post-state.off{{color:#ff9bab}}@media(max-width:850px){{.post-grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}@media(max-width:430px){{.post-grid{{gap:8px}}.post-body{{padding:10px}}.post-cover{{aspect-ratio:3/4}}}}.mode{{display:flex;gap:16px;flex-wrap:wrap;margin:13px 0}}.mode label{{display:flex;align-items:center;gap:8px;margin:0}}.mode input{{width:auto;margin:0;accent-color:var(--purple)}}
.table-wrap{{overflow:auto;padding:0}}table{{border-collapse:collapse;width:100%;min-width:650px;font-size:11px}}th,td{{padding:12px;text-align:left;border-bottom:1px solid #292d43;vertical-align:top;overflow-wrap:anywhere}}th{{background:#191c30;color:#a7abc4;position:sticky;top:0}}td{{color:#d2d4e8}}
.notice{{background:#12382f;color:#91f0c2;border:1px solid #28694f;padding:11px 14px;border-radius:12px;margin-bottom:13px;font-weight:750;animation:fade-up .25s both;box-shadow:0 8px 25px #0002}}
details summary{{color:#d9d7ff}}details[open] summary{{margin-bottom:10px}}
@keyframes fade-up{{from{{opacity:0;transform:translateY(12px)}}to{{opacity:1;transform:translateY(0)}}}}
@keyframes section-in{{from{{opacity:0;transform:translateY(7px)}}to{{opacity:1;transform:translateY(0)}}}}
@keyframes status-pulse{{0%{{box-shadow:0 0 0 0 #5ce0a088}}70%{{box-shadow:0 0 0 7px #5ce0a000}}100%{{box-shadow:0 0 0 0 #5ce0a000}}}}
@keyframes logo-pulse{{0%,100%{{transform:scale(1);opacity:.55}}50%{{transform:scale(1.08);opacity:.15}}}}
@keyframes orbit{{to{{transform:rotate(360deg)}}}}@keyframes float{{0%,100%{{transform:translateY(0) rotate(0)}}50%{{transform:translateY(-9px) rotate(12deg)}}}}

/* Mokivo motion layer: cinematic feel with compositor-friendly transforms */
body:after{{content:"";position:fixed;z-index:-1;pointer-events:none;width:62vw;height:62vw;max-width:760px;max-height:760px;left:-22vw;top:24vh;border-radius:50%;background:radial-gradient(circle,#715cff30 0%,#3d4fd01a 38%,transparent 70%);animation:nebula-drift 24s ease-in-out infinite alternate}}
.shell:after{{content:"";position:fixed;z-index:-1;pointer-events:none;width:48vw;height:48vw;max-width:620px;max-height:620px;right:-18vw;bottom:-15vh;border-radius:50%;background:radial-gradient(circle,#28c9d52b 0%,#3c5a9e15 42%,transparent 70%);animation:nebula-drift 29s ease-in-out infinite alternate-reverse}}
.hero{{background-size:220% 220%;animation:fade-up .65s .06s both,hero-flow 13s ease-in-out infinite alternate;box-shadow:0 20px 65px #352a8a35,0 0 34px #7765ff12}}
.hero:before{{width:390px;height:390px;border-color:#ffffff30;box-shadow:0 0 0 30px #ffffff0b,0 0 0 65px #ffffff08,0 0 0 105px #ffffff05;animation:orbit 28s linear infinite,ring-breathe 5s ease-in-out infinite}}
.hero:after{{text-shadow:0 0 18px #fff9,0 0 38px #a99cff;animation:float 4.5s ease-in-out infinite,star-glow 3s ease-in-out infinite}}
.logo{{animation:logo-hover 5s ease-in-out infinite;box-shadow:0 8px 35px #7765ff66,0 0 24px #7765ff35}}
.status{{box-shadow:0 0 24px #5ce0a00c;transition:box-shadow .3s}}
.status:hover{{box-shadow:0 0 25px #5ce0a02b}}
.nav{{position:relative;overflow:hidden}}
.nav:before{{content:"";position:absolute;inset:0;background:linear-gradient(105deg,transparent 20%,#ffffff0c 48%,transparent 76%);transform:translateX(-120%);transition:transform .55s ease}}
.nav:hover:before{{transform:translateX(120%)}}
.nav.active{{box-shadow:inset 3px 0 0 #9a8cff,0 0 22px #7665ff13}}
.stat,.card{{background:linear-gradient(145deg,#191b31f2,#101322f2 58%,#17172bf2)}}
.stat{{animation:fade-up .65s both}}
.stat:nth-child(2){{animation-delay:.07s}}.stat:nth-child(3){{animation-delay:.14s}}.stat:nth-child(4){{animation-delay:.21s}}
.stat-value{{background:linear-gradient(100deg,#fff 20%,#c8c0ff 48%,#8de9f2 70%,#fff 90%);background-size:220% auto;background-clip:text;-webkit-background-clip:text;color:transparent;animation:number-shine 7s linear infinite}}
.card{{transition:transform .28s cubic-bezier(.2,.8,.2,1),border-color .28s,box-shadow .28s}}
.card:hover{{border-color:#6559a877;box-shadow:0 15px 42px #0005,0 0 25px #7665ff0c}}
.section.active{{animation:section-in .42s cubic-bezier(.2,.8,.2,1) both}}
.section.active .card,.section.active .campaign{{animation:card-rise .48s cubic-bezier(.2,.8,.2,1) both}}
.section.active .card:nth-of-type(2),.section.active .campaign:nth-child(2){{animation-delay:.06s}}
.section.active .card:nth-of-type(3),.section.active .campaign:nth-child(3){{animation-delay:.12s}}
button.primary,button.secondary,button.danger{{position:relative;overflow:hidden}}
button.primary:before,button.secondary:before,button.danger:before{{content:"";position:absolute;inset:0;background:linear-gradient(110deg,transparent 25%,#ffffff24 50%,transparent 75%);transform:translateX(-130%);transition:transform .6s ease}}
button.primary:hover:before,button.secondary:hover:before,button.danger:hover:before{{transform:translateX(130%)}}
button.primary:hover{{box-shadow:0 8px 26px #6e5ce577}}
.switch{{position:relative}}
.switch.on{{box-shadow:0 0 0 4px #8b7cff16,0 0 20px #8b7cff35}}
.pill.on{{box-shadow:0 0 14px #5ce0a018}}
.table-wrap{{border-color:#343851}}
tbody tr{{transition:background .2s,transform .2s}}
tbody tr:hover{{background:#ffffff08}}
.notice{{box-shadow:0 8px 25px #0002,0 0 22px #5ce0a012}}
@keyframes nebula-drift{{0%{{transform:translate3d(0,0,0) scale(1)}}100%{{transform:translate3d(9vw,-7vh,0) scale(1.16)}}}}
@keyframes hero-flow{{0%{{background-position:0% 50%}}100%{{background-position:100% 50%}}}}
@keyframes ring-breathe{{0%,100%{{opacity:.55;scale:1}}50%{{opacity:1;scale:1.035}}}}
@keyframes star-glow{{0%,100%{{opacity:.48}}50%{{opacity:.95}}}}
@keyframes logo-hover{{0%,100%{{transform:translateY(0) rotate(0)}}50%{{transform:translateY(-3px) rotate(2deg)}}}}
@keyframes card-sheen{{0%{{background-position:0% 50%}}100%{{background-position:100% 50%}}}}
@keyframes number-shine{{0%{{background-position:100% center}}100%{{background-position:-120% center}}}}
@keyframes card-rise{{from{{opacity:0;transform:translateY(15px) scale(.985)}}to{{opacity:1;transform:translateY(0) scale(1)}}}}


/* Full-dashboard motion polish: transforms/opacity only for continuous motion. */
body{{background-image:radial-gradient(ellipse at 8% 8%,#604bd52b 0,transparent 34%),radial-gradient(ellipse at 92% 28%,#18b6c52a 0,transparent 30%),linear-gradient(145deg,#080912,#0b1020 55%,#080912)}}
body:before{{opacity:.20;background-size:46px 46px}}
.shell{{isolation:isolate}}
header{{position:relative}}
.logo{{animation:logo-hover 5.5s ease-in-out infinite}}
.hero{{background-image:linear-gradient(115deg,#211c48 0%,#40358e 48%,#176071 100%);background-size:220% 220%;animation:fade-up .65s .06s both,hero-flow 16s ease-in-out infinite alternate;box-shadow:0 20px 65px #352a8a35,0 0 34px #7765ff12}}
.hero:before{{width:390px;height:390px;border-color:#ffffff30;box-shadow:0 0 0 30px #ffffff0b,0 0 0 65px #ffffff08,0 0 0 105px #ffffff05;animation:orbit 34s linear infinite,ring-breathe 7s ease-in-out infinite}}
.hero:after{{text-shadow:0 0 18px #fff9,0 0 38px #a99cff;animation:float 5.5s ease-in-out infinite,star-glow 4s ease-in-out infinite}}
.nav{{position:relative;overflow:hidden;isolation:isolate}}
.nav:before{{content:"";position:absolute;inset:0;z-index:-1;background:linear-gradient(105deg,transparent 20%,#ffffff12 48%,transparent 76%);transform:translateX(-130%);transition:transform .65s ease}}
.nav:hover:before{{transform:translateX(130%)}}
.nav.active{{box-shadow:inset 3px 0 0 #9a8cff,0 0 22px #7665ff18}}
.stat,.card{{background:linear-gradient(145deg,#191b31f2,#101322f2 58%,#17172bf2)}}
.stat{{animation:card-rise .62s cubic-bezier(.2,.8,.2,1) both}}
.stat:nth-child(2){{animation-delay:.08s}}.stat:nth-child(3){{animation-delay:.16s}}.stat:nth-child(4){{animation-delay:.24s}}
.stat-value{{background:linear-gradient(100deg,#fff 20%,#c8c0ff 48%,#8de9f2 70%,#fff 90%);background-size:220% auto;background-clip:text;-webkit-background-clip:text;color:transparent;animation:number-shine 8s linear infinite}}
.card{{transition:transform .28s cubic-bezier(.2,.8,.2,1),border-color .28s,box-shadow .28s}}
.card:hover{{border-color:#6559a877;box-shadow:0 15px 42px #0005,0 0 25px #7665ff0c}}
.section.active{{animation:section-in .42s cubic-bezier(.2,.8,.2,1) both}}
.section.active>.card,.section.active .card,.section.active .campaign{{animation:card-rise .5s cubic-bezier(.2,.8,.2,1) both}}
.section.active .card:nth-of-type(2),.section.active .campaign:nth-child(2){{animation-delay:.07s}}
.section.active .card:nth-of-type(3),.section.active .campaign:nth-child(3){{animation-delay:.14s}}
button.primary,button.secondary,button.danger{{position:relative;overflow:hidden}}
button.primary:before,button.secondary:before,button.danger:before{{content:"";position:absolute;inset:0;background:linear-gradient(110deg,transparent 25%,#ffffff24 50%,transparent 75%);transform:translateX(-130%);transition:transform .65s ease;pointer-events:none}}
button.primary:hover:before,button.secondary:hover:before,button.danger:hover:before{{transform:translateX(130%)}}
button.primary:hover{{box-shadow:0 8px 26px #6e5ce577}}
.switch{{position:relative}}
.switch.on{{box-shadow:0 0 0 4px #8b7cff16,0 0 20px #8b7cff35}}
.switch:after{{will-change:transform}}
.pill.on{{box-shadow:0 0 14px #5ce0a018}}
input,textarea{{transition:border-color .22s,box-shadow .22s,background .22s}}
input:focus,textarea:focus{{background:#11152a}}
.table-wrap{{border-color:#343851}}
tbody tr{{transition:background .2s}}
tbody tr:hover{{background:#ffffff08}}
.notice{{box-shadow:0 8px 25px #0002,0 0 22px #5ce0a012}}
.post-card{{animation:card-rise .52s cubic-bezier(.2,.8,.2,1) both;animation-delay:calc(var(--i,0)*45ms)}}
.post-cover-wrap{{overflow:hidden}}
.post-cover{{transition:transform .7s cubic-bezier(.2,.8,.2,1),filter .7s}}
.post-card:hover .post-cover{{transform:scale(1.055);filter:saturate(1.12)}}
.post-cover-wrap:after{{content:"";position:absolute;inset:0;pointer-events:none;background:linear-gradient(115deg,transparent 20%,#ffffff13 48%,transparent 76%);transform:translateX(-130%);transition:transform .85s ease}}
.post-card:hover .post-cover-wrap:after{{transform:translateX(130%)}}
.post-state{{transition:color .2s}}
.post-toggle{{transition:box-shadow .25s,background .25s}}
.post-toggle:active:after{{transform:scale(.88)}}
.post-open{{display:inline-block;margin-top:8px;transition:transform .2s,color .2s}}
.post-open:hover{{transform:translateX(3px);color:#fff}}
@keyframes nebula-drift{{0%{{transform:translate3d(0,0,0) scale(1)}}100%{{transform:translate3d(5vw,-4vh,0) scale(1.08)}}}}
@keyframes hero-flow{{0%{{background-position:0% 50%}}100%{{background-position:100% 50%}}}}
@keyframes ring-breathe{{0%,100%{{opacity:.55;scale:1}}50%{{opacity:1;scale:1.035}}}}
@keyframes star-glow{{0%,100%{{opacity:.48}}50%{{opacity:.95}}}}
@keyframes logo-hover{{0%,100%{{transform:translateY(0) rotate(0)}}50%{{transform:translateY(-3px) rotate(2deg)}}}}
@keyframes number-shine{{0%{{background-position:100% center}}100%{{background-position:-120% center}}}}
@keyframes card-rise{{from{{opacity:0;transform:translateY(15px) scale(.985)}}to{{opacity:1;transform:translateY(0) scale(1)}}}}

@media(hover:none){{.card:hover,.post-card:hover{{transform:none}}.post-card:hover .post-cover{{transform:none;filter:none}}}}
@media(prefers-reduced-motion:reduce){{body:before,body:after,.shell:after,.hero,.hero:before,.hero:after,.logo,.stat-value{{animation:none!important}}}}


.analytics-card{{overflow:hidden;position:relative}}
.analytics-heading{{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:18px}}
.eyebrow{{color:#a99cff;font-size:9px;letter-spacing:1.7px;font-weight:900}}
.live-chip{{font-size:9px;font-weight:900;letter-spacing:.7px;color:#80e9bd;border:1px solid #3b8c6d66;background:#143a303d;border-radius:30px;padding:6px 9px;white-space:nowrap}}
.metric-list{{display:grid;gap:17px}}
.metric-top{{display:flex;justify-content:space-between;gap:12px;color:#dfe0f5;font-size:12px;margin-bottom:7px}}
.metric-top b{{font-variant-numeric:tabular-nums;color:#fff}}
.metric-track{{height:8px;border-radius:20px;background:#252941;overflow:hidden;box-shadow:inset 0 1px 3px #0008}}
.metric-track span{{display:block;width:var(--metric);height:100%;border-radius:inherit;background:linear-gradient(90deg,var(--metric-color),#ffffffaa);box-shadow:0 0 15px color-mix(in srgb,var(--metric-color),transparent 55%);transform-origin:left;animation:metric-fill 1s cubic-bezier(.2,.8,.2,1) both}}
.analytics-note{{margin:18px 0 0;line-height:1.6}}
@keyframes metric-fill{{from{{transform:scaleX(.02);opacity:.4}}to{{transform:scaleX(1);opacity:1}}}}

@media(max-width:850px){{.shell{{padding:18px 13px 42px}}.layout{{grid-template-columns:1fr;gap:12px}}aside{{position:sticky;top:0;z-index:5;display:flex;overflow-x:auto;gap:4px;padding:6px;background:#101322f2;scrollbar-width:none}}aside::-webkit-scrollbar{{display:none}}.nav{{flex:0 0 auto;white-space:nowrap;width:auto;padding:9px 11px;margin:0;font-size:12px}}.nav:hover{{transform:none}}.nav span{{width:22px;height:22px}}.hero{{padding:23px 20px}}.stats{{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}}.campaign-grid{{grid-template-columns:1fr}}}}
@media(max-width:430px){{.shell{{padding:14px 10px 35px}}header{{margin-bottom:16px}}.logo{{width:42px;height:42px}}h1{{font-size:18px}}.status{{padding:8px 10px;font-size:10px}}.hero{{border-radius:19px;padding:20px 17px}}.stat{{padding:13px}}.stat-value{{font-size:25px}}.card{{padding:15px}}.section-head{{align-items:center}}}}
@media(prefers-reduced-motion:reduce){{*,*:before,*:after{{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}}}
</style></head><body><div class="shell"><header><div class="brand"><div class="logo">M</div><div><h1>Mokivo Space</h1><div class="muted">Instagram automation · Control center</div></div></div><div class="status">● {'Paused' if paused else 'System running'}</div></header>
{f'<div class="notice">{esc(notice_text)}</div>' if notice_text else ''}
<div class="layout"><aside><button class="nav active" data-tab="overview"><span>◫</span>Overview</button><button class="nav" data-tab="dm"><span>✉</span>DM automation</button><button class="nav" data-tab="campaigns"><span>⌘</span>Campaigns</button><button class="nav" data-tab="posts"><span>▣</span>Post manager</button><button class="nav" data-tab="public"><span>↗</span>Public replies</button><button class="nav" data-tab="analytics"><span>▥</span>Analytics</button><button class="nav" data-tab="activity"><span>◷</span>Activity logs</button></aside><main class="content">
<div class="hero"><small>MOKIVO SPACE / AUTOMATION</small><h2>Your Instagram, on autopilot.</h2><p>Manage comment-to-DM campaigns, public replies and automation activity.</p></div>
<div class="stats"><div class="stat"><div class="stat-label">COMMENTS TRACKED</div><div class="stat-value">{total}</div></div><div class="stat"><div class="stat-label">DMs SENT</div><div class="stat-value">{sent}</div></div><div class="stat"><div class="stat-label">PUBLIC REPLIES</div><div class="stat-value">{public_sent}</div></div><div class="stat"><div class="stat-label">FAILED ACTIONS</div><div class="stat-value">{failed}</div></div></div>
<section id="overview" class="section active"><div class="section-head"><h2>Quick controls</h2><span class="hint">Changes save instantly</span></div><div class="card"><div class="row"><div><div class="row-title">Automation master switch</div><div class="row-desc">Pause all comment automation without deleting campaigns.</div></div><form class="switch-form" method="post" action="/bot/toggle"><button class="switch {'on' if not paused else ''}" aria-label="Toggle bot" name="paused" value="{'1' if not paused else '0'}"></button></form></div><div class="row"><div><div class="row-title">Public replies</div><div class="row-desc">Optional public response alongside the DM flow.</div></div><form class="switch-form" method="post" action="/settings/public"><button class="switch {'on' if public else ''}" aria-label="Toggle public replies"></button></form></div></div></section>
<section id="dm" class="section"><div class="section-head"><h2>DM automation</h2><span class="hint">Keyword + fallback</span></div><div class="card"><div class="row-title">Choose how DMs are sent</div><div class="hint">Keyword campaign messages take priority. Unmatched comments get your custom fallback DM when Both is selected.</div><form method="post" action="/settings/dm"><div class="mode"><label><input type="radio" name="dm_mode" value="both" {'checked' if mode == 'both' else ''}>Both</label><label><input type="radio" name="dm_mode" value="keywords" {'checked' if mode == 'keywords' else ''}>Keywords only</label></div><label>Custom fallback DM<textarea name="default_dm" required>{html.escape(fallback)}</textarea></label><button class="primary">Save DM settings</button></form></div></section>
<section id="campaigns" class="section"><div class="section-head"><h2>Keyword campaigns</h2><span class="hint">{len(campaigns)} configured</span></div><div class="campaign-grid">{cards or '<div class="card">No campaigns yet.</div>'}</div><details class="card" style="margin-top:12px"><summary style="font-weight:800;cursor:pointer">＋ Add a campaign</summary><form method="post" action="/campaign/add"><label>Keyword<input name="keyword" maxlength="40" placeholder="e.g. DETAILS" required></label><label>DM message<textarea name="message" required placeholder="Write the message..."></textarea></label><button class="primary">Create campaign</button></form></details></section>
<section id="posts" class="section"><div class="section-head"><div><h2>Post manager</h2><span class="hint">Choose which posts can trigger automation.</span></div><div class="actions" style="margin:0"><button class="secondary" id="posts-refresh" type="button">↻ Refresh posts</button></div></div><div class="card"><div class="row"><div><div class="row-title">Post automation controls</div><div class="row-desc">Turn off individual reels or posts without affecting the rest of your account.</div></div><div class="actions" style="margin:0"><button class="secondary" id="posts-enable-all" type="button">Enable all</button><button class="secondary" id="posts-disable-all" type="button">Disable all</button></div></div></div><div id="posts-status" class="hint" role="status">Loading your recent Instagram posts…</div><div id="posts-grid" class="post-grid"></div><div class="hint" style="margin-top:10px">Showing up to 50 recent posts. Reel/video covers use Instagram's thumbnail when available.</div></section>
<section id="public" class="section"><div class="section-head"><h2>Public replies</h2><span class="hint">Optional feature</span></div><div class="card"><div class="row"><div><div class="row-title">Enable public replies</div><div class="row-desc">Independent of DM automation. Meta permissions and reply limits apply.</div></div><form class="switch-form" method="post" action="/settings/public"><button class="switch {'on' if public else ''}" aria-label="Toggle public replies"></button></form></div><form method="post" action="/settings/public-message"><label>Public reply text<textarea name="public_reply_message" required>{html.escape(public_message)}</textarea></label><button class="primary">Save public reply</button></form></div></section>
<section id="analytics" class="section"><div class="section-head"><h2>Analytics</h2><span class="hint">Lifetime bot activity</span></div><div class="card analytics-card"><div class="analytics-heading"><div><small class="eyebrow">PERFORMANCE SNAPSHOT</small><h3>Automation breakdown</h3></div><span class="live-chip">● BOT TOTALS</span></div><div class="metric-list">{analytics_rows}</div><p class="hint analytics-note">Bars show each count as a share of comments tracked, not a timeline. Post views, reach, likes and follower growth need a separate Instagram Insights API integration; this bot does not currently collect them.</p></div></section>
<section id="activity" class="section"><div class="section-head"><h2>Activity logs</h2><span class="hint">Latest 100 comments · UTC</span></div><div class="card table-wrap"><table><thead><tr><th>Time</th><th>Account</th><th>Comment</th><th>DM result</th><th>Public result</th></tr></thead><tbody>{log_rows or '<tr><td colspan="5">No activity yet.</td></tr>'}</tbody></table></div></section>
</main></div></div>
<script>
(()=>{{
 const navs=[...document.querySelectorAll('.nav')],secs=[...document.querySelectorAll('.section')];
 const activate=(id)=>{{const safe=secs.some(s=>s.id===id)?id:'overview';navs.forEach(n=>n.classList.toggle('active',n.dataset.tab===safe));secs.forEach(s=>s.classList.toggle('active',s.id===safe));try{{sessionStorage.setItem('mokivo-tab',safe)}}catch(e){{}}}};
 navs.forEach(n=>n.addEventListener('click',()=>{{activate(n.dataset.tab);if(n.dataset.tab==='posts'&&!postsLoaded)loadPosts()}}));
 let postsLoaded=false,postBusy=false;
 const postsGrid=document.getElementById('posts-grid'),postsStatus=document.getElementById('posts-status');
 const escHtml=v=>String(v??'').replace(/[&<>\"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}}[c]));
 async function postAction(path,body){{const r=await fetch(path,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(body||{{}})}});if(!r.ok){{let msg='Request failed';try{{msg=(await r.json()).detail||msg}}catch(e){{}}throw new Error(msg)}}return r.json()}}
 async function loadPosts(force=false){{if(postBusy)return;postBusy=true;postsStatus.textContent='Loading your Instagram posts…';postsStatus.classList.add('loading-pulse');if(force)postsGrid.innerHTML='';try{{const r=await fetch('/api/posts',{{cache:'no-store'}});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not load posts');const items=data.posts||[];postsGrid.innerHTML=items.map((p,i)=>{{const cover=p.thumbnail_url||p.media_url||'';const caption=(p.caption||'No caption').trim();const date=p.published_at?new Date(p.published_at).toLocaleDateString():'';const type=(p.media_type||'POST')==='VIDEO'?'REEL / VIDEO':(p.media_type||'POST');return `<article class="card post-card" style="--i:${{i}}"><div class="post-cover-wrap">${{cover?`<img class="post-cover" src="${{escHtml(cover)}}" alt="Instagram post cover" loading="lazy" onerror="this.style.display='none'">`:`<div class="post-cover" style="display:grid;place-items:center;color:#a99cff">MOKIVO</div>`}}<span class="post-type">${{escHtml(type)}}</span></div><div class="post-body"><div class="post-caption">${{escHtml(caption.slice(0,105))}}${{caption.length>105?'…':''}}</div><div class="post-meta">${{escHtml(date)}} · ID ${{escHtml(String(p.post_id).slice(-7))}}</div><div class="post-controls"><span class="post-state ${{p.enabled?'on':'off'}}">${{p.enabled?'AUTOMATION ON':'AUTOMATION OFF'}}</span><button type="button" class="switch ${{p.enabled?'on':''}} post-toggle" data-id="${{escHtml(p.post_id)}}" data-enabled="${{p.enabled?'1':'0'}}" aria-label="Toggle automation for post"></button></div>${{p.permalink?`<a class="post-open" href="${{escHtml(p.permalink)}}" target="_blank" rel="noopener">Open on Instagram ↗</a>`:''}}</div></article>`}}).join('');postsStatus.classList.remove('loading-pulse');postsStatus.textContent=items.length?`Showing ${{items.length}} recent posts for @${{data.username||'your account'}}.`:'No posts were returned by Instagram.';postsLoaded=true}}catch(e){{postsStatus.classList.remove('loading-pulse');postsStatus.textContent='Could not load posts: '+e.message+' — check Instagram API permissions and try refresh.';postsLoaded=false}}finally{{postBusy=false}}}}
 postsGrid.addEventListener('click',async e=>{{const b=e.target.closest('.post-toggle');if(!b)return;const old=b.dataset.enabled==='1',id=b.dataset.id;b.disabled=true;try{{await postAction('/api/posts/'+encodeURIComponent(id)+'/toggle',{{enabled:!old}});await loadPosts(true)}}catch(err){{postsStatus.textContent='Could not save this post: '+err.message}}finally{{b.disabled=false}}}});
 document.getElementById('posts-refresh').addEventListener('click',()=>loadPosts(true));
 document.getElementById('posts-enable-all').addEventListener('click',async()=>{{try{{await postAction('/api/posts/bulk',{{enabled:true}});await loadPosts(true)}}catch(e){{postsStatus.textContent=e.message}}}});
 document.getElementById('posts-disable-all').addEventListener('click',async()=>{{if(!confirm('Disable automation on all posts?'))return;try{{await postAction('/api/posts/bulk',{{enabled:false}});await loadPosts(true)}}catch(e){{postsStatus.textContent=e.message}}}});
 let saved='overview';try{{saved=sessionStorage.getItem('mokivo-tab')||'overview'}}catch(e){{}}activate(saved);if(saved==='posts')loadPosts();
 document.querySelectorAll('.stat-value').forEach(el=>{{const target=Number(el.textContent.trim());if(!Number.isFinite(target)||target<=0)return;const duration=650,start=performance.now();const tick=now=>{{const p=Math.min(1,(now-start)/duration);el.textContent=Math.round(target*(1-Math.pow(1-p,3))).toLocaleString();if(p<1)requestAnimationFrame(tick)}};el.textContent='0';requestAnimationFrame(tick)}});
 document.querySelectorAll('form').forEach(f=>f.addEventListener('submit',e=>{{const b=e.submitter;if(b&&b.name==='action'&&b.value==='delete'&&!confirm('Delete this campaign?'))e.preventDefault();}}));
 const notice=document.querySelector('.notice');if(notice){{notice.setAttribute('role','status');setTimeout(()=>{{notice.style.transition='opacity .3s,transform .3s';notice.style.opacity='0';notice.style.transform='translateY(-5px)';setTimeout(()=>notice.remove(),320)}},3200)}}
}})();
</script></main></body></html>"""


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


@app.get("/api/posts")
def list_posts(_: bool = Depends(require_admin)):
    """Fetch recent media from the connected Instagram account and merge saved switches."""
    try:
        account_response = httpx.get(
            f"{API}/me/assigned_instagram_accounts", headers=AUTH,
            params={"fields": "id,username"}, timeout=20,
        )
        account_response.raise_for_status()
        accounts = account_response.json().get("data", [])
        if not accounts:
            raise HTTPException(404, "No assigned Instagram account was found. Reconnect the account first.")
        account = accounts[0]
        account_id = str(account["id"])
        media_response = httpx.get(
            f"{API}/{account_id}/media", headers=AUTH,
            params={"fields": "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp", "limit": 50},
            timeout=25,
        )
        media_response.raise_for_status()
        media_items = media_response.json().get("data", [])
        for item in media_items:
            post_id = str(item.get("id", "")).strip()
            if not post_id:
                continue
            db(
                "INSERT INTO post_controls(post_id,account_id,caption,media_type,thumbnail_url,media_url,permalink,published_at,enabled) VALUES(?,?,?,?,?,?,?,?,1) ON CONFLICT(post_id) DO UPDATE SET account_id=excluded.account_id,caption=excluded.caption,media_type=excluded.media_type,thumbnail_url=excluded.thumbnail_url,media_url=excluded.media_url,permalink=excluded.permalink,published_at=excluded.published_at,updated_at=CURRENT_TIMESTAMP",
                (post_id, account_id, item.get("caption", ""), item.get("media_type", ""), item.get("thumbnail_url", ""), item.get("media_url", ""), item.get("permalink", ""), item.get("timestamp", "")),
            )
        rows, _ = db(
            "SELECT post_id,caption,media_type,thumbnail_url,media_url,permalink,published_at,enabled FROM post_controls WHERE account_id=? ORDER BY published_at DESC LIMIT 50",
            (account_id,), True,
        )
        return {"username": account.get("username", ""), "posts": [
            {"post_id": r[0], "caption": r[1] or "", "media_type": r[2] or "POST", "thumbnail_url": r[3] or "", "media_url": r[4] or "", "permalink": r[5] or "", "published_at": r[6] or "", "enabled": bool(r[7])}
            for r in rows
        ]}
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        detail = "Instagram API rejected the request. Check that the connected token has permission to read account media."
        try:
            detail = exc.response.json().get("error", {}).get("message", detail)
        except Exception:
            pass
        raise HTTPException(502, detail)
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach Instagram. Please try again.")


@app.post("/api/posts/{post_id}/toggle")
async def toggle_post(post_id: str, request: Request, _: bool = Depends(require_admin)):
    if not post_id or len(post_id) > 100:
        raise HTTPException(400, "Invalid post ID")
    body = await request.json()
    enabled = body.get("enabled")
    if not isinstance(enabled, bool):
        raise HTTPException(400, "enabled must be true or false")
    _, count = db("UPDATE post_controls SET enabled=?,updated_at=CURRENT_TIMESTAMP WHERE post_id=?", (1 if enabled else 0, post_id))
    if count == 0:
        raise HTTPException(404, "Post not found. Refresh the post list and try again.")
    return {"ok": True, "post_id": post_id, "enabled": enabled}


@app.post("/api/posts/bulk")
async def bulk_posts(request: Request, _: bool = Depends(require_admin)):
    body = await request.json()
    enabled = body.get("enabled")
    if not isinstance(enabled, bool):
        raise HTTPException(400, "enabled must be true or false")
    db("UPDATE post_controls SET enabled=?,updated_at=CURRENT_TIMESTAMP", (1 if enabled else 0,))
    return {"ok": True, "enabled": enabled}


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
