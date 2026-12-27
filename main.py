import hashlib, hmac, html, os, re, sqlite3
import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse


# ===== EDIT YOUR KEYWORDS AND REPLIES HERE =====
REPLIES = {
    "PRICE": """Hey! 👋 Thanks for showing interest in Mokivo Space.

We help businesses build a stronger Instagram presence through content management, profile optimization and social media services.

Are you looking to grow your business's Instagram presence, or just exploring what we offer?

Would love to know! 🤝""",

    "LINK": """Hey! 👋 Thanks for showing interest in Mokivo Space.

We help businesses build a stronger Instagram presence through content management, profile optimization and social media services.

Are you looking to grow your business's Instagram presence, or just exploring what we offer?

Would love to know! 🤝""",

    "INFO": """Hey! 👋 Thanks for showing interest in Mokivo Space.

We help businesses build a stronger Instagram presence through content management, profile optimization and social media services.

Are you looking to grow your business's Instagram presence, or just exploring what we offer?

Would love to know! 🤝""",
}


TOKEN = os.getenv("ACCESS_TOKEN", "")
APP_SECRET = os.getenv("APP_SECRET", "")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "")
ADMIN_KEY = os.getenv("ADMIN_KEY", "")
API = "https://graph.facebook.com/v26.0"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
app = FastAPI()

def db(sql, args=()):
    con = sqlite3.connect("bot.db")
    with con:
        con.execute("CREATE TABLE IF NOT EXISTS logs(comment_id TEXT PRIMARY KEY,"
                    "username TEXT, text TEXT, status TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP)")
        cur = con.execute(sql, args)
        rows, count = cur.fetchall(), cur.rowcount
    con.close()
    return rows, count

def check_admin(key):
    if not ADMIN_KEY or not hmac.compare_digest(key.encode(), ADMIN_KEY.encode()):
        raise HTTPException(403, "Wrong key")

@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return PlainTextResponse("Bot is running")

@app.get("/privacy")
def privacy():
    return PlainTextResponse(
        "Privacy policy: this app reads comments on its owner's Instagram posts to send "
        "replies. It stores the comment ID, username, comment text and time. Data is not "
        "sold or shared. To have your data deleted, send a DM to the account you commented on.")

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
    for entry in (await request.json()).get("entry", []):
        for change in entry.get("changes", []):
            if change.get("field") == "comments":
                tasks.add_task(handle, entry.get("id"), change.get("value", {}))
    return {"ok": True}

def handle(account_id, c):
    comment_id, text, user = c.get("id"), c.get("text", ""), c.get("from", {})
    if not comment_id or user.get("id") == account_id:  # skip our own comments
        return
    word = next((k for k in REPLIES if re.search(rf"\b{re.escape(k)}\b", text, re.I)), None)
    if not word:
        return
    # Claim the comment first, so the same comment is never answered twice
    _, new = db("INSERT OR IGNORE INTO logs(comment_id,username,text,status) VALUES(?,?,?,?)",
                (comment_id, user.get("username", "?"), text, "sending"))
    if not new:
        return
    try:
        r = httpx.post(f"{API}/{account_id}/messages", headers=AUTH, timeout=20,
                       json={"recipient": {"comment_id": comment_id},
                             "message": {"text": REPLIES[word]}})
        status = "sent" if r.is_success else f"failed: {r.text[:300]}"
    except httpx.HTTPError as e:
        status = f"failed: {type(e).__name__}"
    db("UPDATE logs SET status=? WHERE comment_id=?", (status, comment_id))

@app.get("/connect")
def connect(key: str = ""):
    """Finds your Instagram account and turns on comment notifications for it."""
    check_admin(key)
    found = httpx.get(f"{API}/me/assigned_instagram_accounts", headers=AUTH,
                      params={"fields": "id,username"}, timeout=20).json()
    for a in found.get("data", []):
        a["subscribe"] = httpx.post(f"{API}/{a['id']}/subscribed_apps", headers=AUTH,
                                    data={"subscribed_fields": "comments"}, timeout=20).json()
    return found

@app.get("/logs", response_class=HTMLResponse)
def logs(key: str = ""):
    check_admin(key)
    rows, _ = db("SELECT at,username,text,status FROM logs ORDER BY at DESC LIMIT 50")
    items = "".join("<p>" + "<br>".join(html.escape(str(v)) for v in r) + "</p><hr>" for r in rows)
    return ('<meta name="viewport" content="width=device-width">'
            f"<h2>Comment log (UTC)</h2>{items or 'No matching comments yet.'}")
