"""Unified Login OAuth callback for Mokivo's Instagram integration.
Exchanges the short-lived Facebook user token for a long-lived token before saving.
Install with install_instagram_oauth(app, db, require_admin).
"""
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
        os.environ["ACCESS_TOKEN"] = token
        os.environ["TOKEN"] = token
        main_module = sys.modules.get("main")
        if main_module is not None:
            main_module.TOKEN = token
            main_module.AUTH = {"Authorization": f"Bearer {token}"}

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
                set_runtime_token(long_token, expires_at)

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
                <p>Your token was saved securely on the Mokivo server. Return to AI Studio and sync Reel performance.</p>
                <p><a style="color:#67e8f9" href="/ai-studio">Open AI Studio</a></p></body></html>"""
            )
        except Exception as exc:
            return HTMLResponse(
                "<h2>Instagram connection failed.</h2><p>"
                + html.escape(type(exc).__name__)
                + ". Try again, and check the Render logs if it continues.</p>",
                status_code=502,
            )
