"""Unified Login OAuth callback for Mokivo's Instagram integration.
Exchanges the short-lived Facebook user token for a long-lived token before saving.
Install with install_instagram_oauth(app, db, require_admin).
"""
import asyncio
import html
import os
import secrets
import sys
import time
from urllib.parse import urlencode

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

GRAPH = "https://graph.facebook.com/v26.0"
DEFAULT_REDIRECT = "https://mokivo-ai-test.onrender.com/instagram/callback"


def install_instagram_oauth(app, db, require_admin):
    db("""CREATE TABLE IF NOT EXISTS instagram_oauth_states (
        state TEXT PRIMARY KEY, created_at REAL NOT NULL
    )""")

    db("""CREATE TABLE IF NOT EXISTS instagram_accounts (
        account_id TEXT PRIMARY KEY,
        username TEXT NOT NULL DEFAULT '',
        name TEXT NOT NULL DEFAULT '',
        access_token TEXT NOT NULL,
        expires_at REAL,
        connected_at REAL NOT NULL,
        updated_at REAL NOT NULL
    )""")

    def redirect_uri():
        return os.getenv("INSTAGRAM_REDIRECT_URI", DEFAULT_REDIRECT).strip().rstrip("/")

    def set_runtime_token(token, expires_at=None):
        db(
            "INSERT INTO settings(name,value) VALUES(?,?) "
            "ON CONFLICT(name) DO UPDATE SET value=excluded.value",
            ("instagram_access_token", token),
        )
        if expires_at is not None:
            db(
                "INSERT INTO settings(name,value) VALUES(?,?) "
                "ON CONFLICT(name) DO UPDATE SET value=excluded.value",
                ("instagram_token_expires_at", str(int(expires_at))),
            )
        else:
            # Never carry the previous account's expiry onto a newly selected token.
            db("DELETE FROM settings WHERE name=?", ("instagram_token_expires_at",))
        os.environ["ACCESS_TOKEN"] = token
        os.environ["TOKEN"] = token
        main_module = sys.modules.get("main")
        if main_module is not None:
            main_module.TOKEN = token
            main_module.AUTH = {"Authorization": f"Bearer {token}"}

    def set_active_account(account_id):
        rows, _ = db(
            "SELECT access_token,expires_at FROM instagram_accounts WHERE account_id=?",
            (str(account_id),), True,
        )
        if not rows:
            raise HTTPException(404, "Instagram account is not connected.")
        account_token, expires_at = rows[0]
        db(
            "INSERT INTO settings(name,value) VALUES(?,?) "
            "ON CONFLICT(name) DO UPDATE SET value=excluded.value",
            ("active_instagram_account_id", str(account_id)),
        )
        set_runtime_token(account_token, expires_at)

    @app.get("/instagram/accounts")
    def instagram_accounts(_=Depends(require_admin)):
        active_rows, _ = db(
            "SELECT value FROM settings WHERE name=?",
            ("active_instagram_account_id",), True,
        )
        active_id = str(active_rows[0][0]) if active_rows else ""
        rows, _ = db(
            "SELECT account_id,username,name,expires_at,connected_at "
            "FROM instagram_accounts ORDER BY username,account_id", fetch=True,
        )
        return {
            "active_account_id": active_id,
            "accounts": [
                {"id": str(row[0]), "username": str(row[1] or ""),
                 "name": str(row[2] or ""), "expires_at": row[3],
                 "connected_at": row[4], "active": str(row[0]) == active_id}
                for row in rows
            ],
        }

    @app.post("/instagram/accounts/{account_id}/activate")
    def activate_instagram_account(account_id: str, _=Depends(require_admin)):
        set_active_account(account_id)
        return {"ok": True, "active_account_id": str(account_id)}

    @app.get("/instagram/accounts/manage", response_class=HTMLResponse)
    def manage_instagram_accounts(_=Depends(require_admin)):
        return HTMLResponse("""<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Mokivo · Instagram accounts</title><style>
        *{box-sizing:border-box}body{margin:0;background:#09090d;color:#f7f2f4;font:15px system-ui;padding:22px}
        main{max-width:680px;margin:auto}.panel{background:#151117;border:1px solid #49202c;border-radius:18px;padding:18px;margin:14px 0}
        h1{font-size:25px;margin:4px 0 8px}.muted{color:#b9aab0;line-height:1.5}
        button,a{border:1px solid #8f293e;border-radius:11px;padding:11px 14px;background:linear-gradient(110deg,#7d172c,#e52c4d,#641126);background-size:200% 200%;color:white;font-weight:700;text-decoration:none;cursor:pointer}
        .account{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:13px 0;border-top:1px solid #38232a}
        .account small{display:block;color:#b9aab0;margin-top:3px}.active{color:#ff7188;font-size:12px;font-weight:800}
        #msg{color:#ff9bad;min-height:22px}@media(max-width:480px){.account{align-items:flex-start;flex-direction:column}}
        </style><main><h1>Instagram accounts</h1><p class="muted">Connect eligible Business or Creator accounts through Meta. Each connection is stored separately; choose which account Mokivo should operate.</p>
        <section class="panel"><button onclick="location.href='/instagram/connect'">＋ Connect another Instagram account</button></section>
        <section class="panel"><h3>Connected accounts</h3><div id="accounts" class="muted">Loading…</div><p id="msg"></p></section>
        <p><a href="/jarvis">← Back to Jarvis</a></p></main><script>
        async function load(){const root=document.getElementById('accounts'),msg=document.getElementById('msg');try{
          const r=await fetch('/instagram/accounts');if(!r.ok)throw Error('Could not load accounts ('+r.status+')');const d=await r.json();
          if(!d.accounts.length){root.textContent='No Instagram accounts connected yet.';return}
          root.innerHTML='';for(const a of d.accounts){const row=document.createElement('div');row.className='account';const info=document.createElement('div');const name=document.createElement('strong');name.textContent='@'+(a.username||a.id);info.append(name);const meta=document.createElement('small');meta.textContent=a.name||'Instagram professional account';info.append(meta);if(a.active){const tag=document.createElement('span');tag.className='active';tag.textContent='ACTIVE';info.append(tag)}
          const btn=document.createElement('button');btn.textContent=a.active?'Selected':'Switch to this';btn.disabled=a.active;btn.onclick=async()=>{btn.disabled=true;try{const x=await fetch('/instagram/accounts/'+encodeURIComponent(a.id)+'/activate',{method:'POST'});if(!x.ok)throw Error('Switch failed ('+x.status+')');msg.textContent='Active account switched.';await load()}catch(e){msg.textContent=e.message;btn.disabled=false}};row.append(info,btn);root.append(row)}
        }catch(e){root.textContent=e.message}}load();</script></html>""")

    # Restore the connected token after a Render restart.
    try:
        rows, _ = db(
            "SELECT value FROM settings WHERE name=?",
            ("instagram_access_token",),
            True,
        )
        if rows and rows[0][0]:
            set_runtime_token(rows[0][0])
    except Exception:
        pass

    async def refresh_long_lived_token_if_needed():
        """Extend a still-valid Facebook user token before its recorded expiry."""
        rows, _ = db(
            "SELECT value FROM settings WHERE name=?",
            ("instagram_access_token",),
            True,
        )
        token = rows[0][0] if rows and rows[0][0] else ""
        expiry_rows, _ = db(
            "SELECT value FROM settings WHERE name=?",
            ("instagram_token_expires_at",),
            True,
        )
        # Migrate the existing single-account connection into the new account
        # table without forcing the user to authorize again.
        if token:
            count_rows, _ = db("SELECT COUNT(*) FROM instagram_accounts", fetch=True)
            if not count_rows or int(count_rows[0][0] or 0) == 0:
                try:
                    async with httpx.AsyncClient(timeout=20) as client:
                        response = await client.get(
                            f"{GRAPH}/me/assigned_instagram_accounts",
                            headers={"Authorization": f"Bearer {token}"},
                            params={"fields": "id,username,name"},
                        )
                    payload = response.json()
                    discovered = payload.get("data", []) if isinstance(payload, dict) else []
                    legacy_expiry = float(expiry_rows[0][0]) if expiry_rows and expiry_rows[0][0] else None
                    now = time.time()
                    for account in discovered:
                        account_id = str(account.get("id") or "").strip()
                        if account_id:
                            db(
                                "INSERT INTO instagram_accounts(account_id,username,name,access_token,expires_at,connected_at,updated_at) "
                                "VALUES(?,?,?,?,?,?,?) ON CONFLICT(account_id) DO NOTHING",
                                (account_id, str(account.get("username") or ""),
                                 str(account.get("name") or ""), token, legacy_expiry, now, now),
                            )
                    if discovered:
                        active_rows, _ = db(
                            "SELECT value FROM settings WHERE name=?",
                            ("active_instagram_account_id",), True,
                        )
                        active_id = str(active_rows[0][0]) if active_rows else ""
                        available = {str(x.get("id")) for x in discovered if x.get("id")}
                        if active_id not in available:
                            active_id = str(discovered[0].get("id") or "")
                        if active_id:
                            set_active_account(active_id)
                except Exception as exc:
                    print(f"[instagram-oauth] legacy_account_migration_failed exception={type(exc).__name__}", flush=True)
        if not token:
            print("[instagram-oauth] token_refresh_skipped reason=missing_token", flush=True)
            return
        if not expiry_rows or not expiry_rows[0][0]:
            # Older manually configured tokens may have no saved expiry. Ask Meta's
            # debug_token endpoint for the real expiry instead of silently losing
            # automatic refresh protection for that account.
            app_id = os.getenv("META_APP_ID", "").strip()
            app_secret = os.getenv("APP_SECRET", "").strip()
            if app_id and app_secret:
                try:
                    async with httpx.AsyncClient(timeout=12) as client:
                        debug_response = await client.get(
                            f"{GRAPH}/debug_token",
                            params={
                                "input_token": token,
                                "access_token": f"{app_id}|{app_secret}",
                            },
                        )
                    debug_response.raise_for_status()
                    debug_data = debug_response.json().get("data", {})
                    recovered_expiry = int(debug_data.get("expires_at") or 0)
                    if debug_data.get("is_valid") and recovered_expiry > 0:
                        db(
                            "INSERT INTO settings(name,value) VALUES(?,?) "
                            "ON CONFLICT(name) DO UPDATE SET value=excluded.value",
                            ("instagram_token_expires_at", str(recovered_expiry)),
                        )
                        db(
                            "UPDATE instagram_accounts SET expires_at=?,updated_at=? WHERE access_token=?",
                            (recovered_expiry, time.time(), token),
                        )
                        expiry_rows = [(str(recovered_expiry),)]
                        print("[instagram-oauth] token_expiry_recovered source=debug_token", flush=True)
                    elif not debug_data.get("is_valid"):
                        print("[instagram-oauth] token_expiry_lookup_failed reason=token_invalid", flush=True)
                except Exception as exc:
                    print(f"[instagram-oauth] token_expiry_lookup_failed exception={type(exc).__name__}", flush=True)
            if not expiry_rows or not expiry_rows[0][0]:
                print("[instagram-oauth] token_refresh_skipped reason=missing_expiry", flush=True)
                return
        try:
            expires_at = int(float(expiry_rows[0][0]))
        except (TypeError, ValueError):
            print("[instagram-oauth] token_refresh_skipped reason=invalid_expiry", flush=True)
            return
        remaining = expires_at - int(time.time())
        if remaining <= 0:
            print("[instagram-oauth] token_refresh_needed reason=token_expired action=reconnect_required", flush=True)
            return
        if remaining > 14 * 86400:
            return

        app_id = os.getenv("META_APP_ID", "").strip()
        app_secret = os.getenv("APP_SECRET", "").strip()
        if not app_id or not app_secret:
            print("[instagram-oauth] token_refresh_failed reason=missing_app_credentials", flush=True)
            return
        try:
            async with httpx.AsyncClient(timeout=25) as client:
                response = await client.get(
                    f"{GRAPH}/oauth/access_token",
                    params={
                        "grant_type": "fb_exchange_token",
                        "client_id": app_id,
                        "client_secret": app_secret,
                        "fb_exchange_token": token,
                    },
                )
            body = response.json()
            renewed = body.get("access_token") if isinstance(body, dict) else None
            if response.is_error or not renewed:
                err = (body.get("error") or {}) if isinstance(body, dict) else {}
                print(
                    "[instagram-oauth] token_refresh_failed "
                    f"http_status={response.status_code} "
                    f"error_code={str(err.get('code') or 'unknown')[:32]} "
                    f"error_subcode={str(err.get('error_subcode') or 'unknown')[:32]} "
                    f"message={str(err.get('message') or 'No error message')[:180]}",
                    flush=True,
                )
                return
            lifetime = int(body.get("expires_in") or 0)
            if lifetime <= 0:
                print("[instagram-oauth] token_refresh_failed reason=missing_expiry", flush=True)
                return
            renewed_expiry = time.time() + lifetime
            active_rows, _ = db(
                "SELECT value FROM settings WHERE name=?",
                ("active_instagram_account_id",), True,
            )
            active_id = str(active_rows[0][0]) if active_rows else ""
            if active_id:
                db(
                    "UPDATE instagram_accounts SET access_token=?,expires_at=?,updated_at=? WHERE access_token=?",
                    (renewed, renewed_expiry, time.time(), token),
                )
            set_runtime_token(renewed, renewed_expiry)
            print(
                "[instagram-oauth] token_refresh_success "
                f"expires_in_days={max(1, round(lifetime / 86400))}",
                flush=True,
            )
        except Exception as exc:
            print(
                f"[instagram-oauth] token_refresh_failed exception={type(exc).__name__}",
                flush=True,
            )

    async def token_refresh_loop():
        # Check on startup and twice daily; only exchange tokens nearing expiry.
        while True:
            await refresh_long_lived_token_if_needed()
            await asyncio.sleep(12 * 60 * 60)

    @app.on_event("startup")
    async def start_instagram_token_refresh():
        asyncio.create_task(token_refresh_loop())

    @app.post("/instagram/refresh")
    async def manually_refresh_instagram_token(_=Depends(require_admin)):
        await refresh_long_lived_token_if_needed()
        expiry_rows, _ = db(
            "SELECT value FROM settings WHERE name=?",
            ("instagram_token_expires_at",),
            True,
        )
        expiry = int(float(expiry_rows[0][0])) if expiry_rows and expiry_rows[0][0] else 0
        if expiry <= int(time.time()):
            raise HTTPException(
                409,
                "The saved Instagram token is expired and cannot be refreshed. Reconnect Instagram.",
            )
        return {"ok": True, "expires_at": expiry}

    @app.get("/instagram/connect")
    def instagram_connect(_=Depends(require_admin)):
        app_id = os.getenv("META_APP_ID", "").strip()
        config_id = os.getenv("META_CONFIG_ID", "").strip()
        if not app_id or not config_id:
            raise HTTPException(
                503,
                "Set META_APP_ID and META_CONFIG_ID in the Render test service first.",
            )
        state = secrets.token_urlsafe(32)
        db(
            "INSERT INTO instagram_oauth_states(state,created_at) VALUES(?,?)",
            (state, time.time()),
        )
        params = {
            "client_id": app_id,
            "config_id": config_id,
            "redirect_uri": redirect_uri(),
            "response_type": "code",
            "state": state,
            "display": "popup",
            "override_default_response_type": "true",
            "prompt": "login",
        }
        return RedirectResponse(
            "https://www.facebook.com/dialog/oauth?" + urlencode(params),
            status_code=302,
        )

    @app.get("/instagram/callback", response_class=HTMLResponse)
    async def instagram_callback(request: Request):
        code = request.query_params.get("code", "")
        state = request.query_params.get("state", "")
        error = (
            request.query_params.get("error_description")
            or request.query_params.get("error")
        )
        if error:
            return HTMLResponse(
                "<h2>Instagram connection was cancelled or declined.</h2><p>"
                + html.escape(error)
                + "</p>",
                status_code=400,
            )
        if not code or not state:
            return HTMLResponse(
                "<h2>Instagram authorization response is incomplete.</h2>"
                "<p>Return to Mokivo and try Connect Instagram again.</p>",
                status_code=400,
            )

        rows, _ = db(
            "SELECT created_at FROM instagram_oauth_states WHERE state=?",
            (state,),
            True,
        )
        if not rows or time.time() - float(rows[0][0]) > 600:
            return HTMLResponse(
                "<h2>Authorization expired.</h2>"
                "<p>Return to Mokivo and start Connect Instagram again.</p>",
                status_code=400,
            )
        db("DELETE FROM instagram_oauth_states WHERE state=?", (state,))

        app_id = os.getenv("META_APP_ID", "").strip()
        app_secret = os.getenv("APP_SECRET", "").strip()
        if not app_id or not app_secret:
            return HTMLResponse(
                "<h2>Mokivo is missing Meta app credentials.</h2>"
                "<p>Set META_APP_ID and APP_SECRET in the Render test service.</p>",
                status_code=503,
            )

        try:
            async with httpx.AsyncClient(timeout=25) as client:
                # Step 1: exchange the one-time OAuth code for a short-lived user token.
                response = await client.get(
                    f"{GRAPH}/oauth/access_token",
                    params={
                        "client_id": app_id,
                        "client_secret": app_secret,
                        "redirect_uri": redirect_uri(),
                        "code": code,
                    },
                )
                payload = response.json()
                token = payload.get("access_token") if isinstance(payload, dict) else None
                if response.is_error or not token:
                    message = (
                        payload.get("error", {}).get(
                            "message", "Meta did not return an access token."
                        )
                        if isinstance(payload, dict)
                        else "Meta did not return an access token."
                    )
                    return HTMLResponse(
                        "<h2>Instagram token exchange failed.</h2><p>"
                        + html.escape(str(message))
                        + "</p><p>Check the Meta app ID, app secret, and exact redirect URL.</p>",
                        status_code=502,
                    )

                # Step 2: exchange the short-lived token for a long-lived (~60 day) token.
                long_response = await client.get(
                    f"{GRAPH}/oauth/access_token",
                    params={
                        "grant_type": "fb_exchange_token",
                        "client_id": app_id,
                        "client_secret": app_secret,
                        "fb_exchange_token": token,
                    },
                )
                long_payload = long_response.json()
                long_token = (
                    long_payload.get("access_token")
                    if isinstance(long_payload, dict)
                    else None
                )
                if long_response.is_error or not long_token:
                    message = (
                        long_payload.get("error", {}).get(
                            "message", "Meta did not return a long-lived access token."
                        )
                        if isinstance(long_payload, dict)
                        else "Meta did not return a long-lived access token."
                    )
                    return HTMLResponse(
                        "<h2>Long-lived token exchange failed.</h2><p>"
                        + html.escape(str(message))
                        + "</p><p>The short-lived token was not saved. Check that this Meta login configuration supports Facebook long-lived user-token exchange, then reconnect.</p>",
                        status_code=502,
                    )

                expires_in = int(long_payload.get("expires_in") or 0)
                expires_at = time.time() + expires_in if expires_in > 0 else None
                # Discover all eligible professional Instagram accounts available
                # to this Meta authorization and save each as its own connection.
                accounts_response = await client.get(
                    f"{GRAPH}/me/assigned_instagram_accounts",
                    headers={"Authorization": f"Bearer {long_token}"},
                    params={"fields": "id,username,name"},
                )
                account_payload = accounts_response.json()
                discovered = account_payload.get("data", []) if isinstance(account_payload, dict) else []
                if accounts_response.is_error or not discovered:
                    detail = ((account_payload.get("error") or {}).get("message")
                              if isinstance(account_payload, dict) else None)
                    return HTMLResponse(
                        "<h2>No eligible Instagram professional account was found.</h2><p>"
                        + html.escape(str(detail or "Check Meta access, account type and permissions."))
                        + "</p><p>No account was added.</p>",
                        status_code=400,
                    )
                now = time.time()
                for account in discovered:
                    account_id = str(account.get("id") or "").strip()
                    if not account_id:
                        continue
                    db(
                        "INSERT INTO instagram_accounts(account_id,username,name,access_token,expires_at,connected_at,updated_at) "
                        "VALUES(?,?,?,?,?,?,?) ON CONFLICT(account_id) DO UPDATE SET "
                        "username=excluded.username,name=excluded.name,access_token=excluded.access_token,"
                        "expires_at=excluded.expires_at,updated_at=excluded.updated_at",
                        (account_id, str(account.get("username") or ""),
                         str(account.get("name") or ""), long_token, expires_at, now, now),
                    )
                active_rows, _ = db(
                    "SELECT value FROM settings WHERE name=?",
                    ("active_instagram_account_id",), True,
                )
                active_id = str(active_rows[0][0]) if active_rows else ""
                valid_ids = {str(x.get("id")) for x in discovered if x.get("id")}
                if active_id not in valid_ids:
                    active_id = str(discovered[0].get("id") or "")
                set_active_account(active_id)

            expiry_note = (
                "Mokivo received a long-lived token. "
                + (
                    "Its reported lifetime is about "
                    + str(max(1, round(expires_in / 86400)))
                    + " days."
                    if expires_in > 0
                    else "Meta did not return an expiry duration."
                )
            )
            return HTMLResponse(
                """<!doctype html><html><meta name="viewport" content="width=device-width,initial-scale=1">
                <body style="font:16px system-ui;background:#0b1020;color:#f4f6fb;padding:28px">
                <h2>Instagram connected to Mokivo.</h2>
                <p>"""
                + html.escape(expiry_note)
                + """</p>
                <p>Your connected Instagram accounts were saved separately on the Mokivo server.</p>
                <p><a style="color:#ff7188" href="/instagram/accounts/manage">Manage Instagram accounts</a></p>
                <p><a style="color:#ff7188" href="/jarvis">Return to Jarvis</a></p></body></html>"""
            )
        except Exception as exc:
            return HTMLResponse(
                "<h2>Instagram connection failed.</h2><p>"
                + html.escape(type(exc).__name__)
                + ". Try again, and check the Render logs if it continues.</p>",
                status_code=502,
            )
