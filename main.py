import base64
import hashlib
import hmac
import html
import os
import re
import sqlite3
from typing import Optional

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, JSONResponse, Response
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
    db("CREATE TABLE IF NOT EXISTS post_dm_rules (post_id TEXT PRIMARY KEY, trigger_mode TEXT NOT NULL DEFAULT 'keyword', keyword TEXT NOT NULL DEFAULT '', message TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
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

from ai_studio import install_ai_studio
install_ai_studio(app, db, require_admin)
from instagram_oauth import install_instagram_oauth
install_instagram_oauth(app, db, require_admin)
from competitor_intel import install_competitor_intel
install_competitor_intel(app, db, require_admin)
from automation_engine import install_automation_engine
install_automation_engine(app, db, require_admin)
from mokivo_action_engine import install_action_engine
install_action_engine(app, db, require_admin)
from mokivo_comment_agent import install_comment_agent
install_comment_agent(app, db, require_admin)
from jarvis_hub import install_jarvis_hub
install_jarvis_hub(app, db, require_admin)
from security_center import install_security_center
install_security_center(app, db, require_admin)
def admin_key(key):
    if not ADMIN_KEY or not hmac.compare_digest(key.encode(), ADMIN_KEY.encode()):
        raise HTTPException(403, "Wrong key")


@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return RedirectResponse("/dashboard", status_code=302)


# Private installable Android PWA. Authenticated dashboard/API responses are never cached.
_ICON_192 = base64.b64decode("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")
_ICON_512 = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAgAAAAIACAIAAAB7GkOtAAAqP0lEQVR42u3daZgU9Z3A8V/3DAMICgoeeBvxYkZJQEUdA2wUjVyigtwMDKDJ8+yzL3bVbLyS59kjIZp9se/CMQrIISAoAnIpeGYXV7KDmYkoLAYkIaJikCAzHLUvZpjpo6q6uru66n98v282K2J3T/V8flXd/e9/4qGRuxxxxKuEyz9zvP/I9W85uf6D2X/kBLgbqX/kuP5Vn78l4gS+/4U96rS7UuCjzn1cnMD3v7BH3XoTITxqJ4RniMvhDvokccJ81E74vxfB/qIT/qN2Sv57UTQIgR+1U/AzpMDfixIy6BTHYNC/lUR/9Ed/9Ed/C/V3RJLoj/7oj/7ob6H+4jkA0B/90R/90d9o/T0GAPqjP/qjP/qbrr/bAEB/9Ed/9Ed/C/TPGgDoj/7oj/7ob4f+6QMA/dEf/dEf/a3RP2UAoD/6oz/6o79N+p8eAOiP/uiP/uhvmf4ikkR/9Ed/9Ed/C/WXhNvHQNEf/dEf/dHfeP0l+2Og6I/+6I/+6G+D/pkDAP3RH/3RH/0t0T9tAKA/+qM/+qO/Pfq3DwD0R3/0R3/0t0r/1gGA/uiP/uiP/rbpLyJJ9Ed/9Ed/9LdQf8dnIRj6oz/6oz/6G6y/eC0EQ3/0R3/0R3+z9XdfCIb+6I/+6I/+xusvAXcEQ3/0R3/0R3/D9JcgO4KhP/qjP/qjv3n6S84dwdAf/dEf/dHfSP3Ff0cw9Ed/9Ed/9DdVf/HZEQz90R/90R/9DdZfvHYEQ3/0R3/0R3+z9RfXhWDoj/7oj/7ob7z+kr0QDP3RH/3RH/1t0D9zIRj6oz/6oz/6W6K/uOwHgP7oj/7oj/4W6C+Z+wGgP/qjP/qjvx36S9p+AOiP/uiP/uhvjf7Svh8A+qM/+qM/+tukv+OzEAz90R/90R/9DdZfvBaCoT/6oz/6o7/Z+os4eewIhv7oj/7oj/7G6C/BdwRDf/RHf/RHf5P0D7ojGPqjP/qjP/obpr8E2REM/dEf/dEf/c3TX3LuCIb+6I/+6I/+Ruov/juCoT/6oz/6o7+p+ovPjmDoj/7oj/7ob7D+4rUQDP3RH/3RH/3N1l9cF4KhP/qjP/qjv/H6S/aOYOiP/uiP/uhvg/6SsRAM/dEf/dEf/S3RP20hGPqjP/qjP/rbo7+4bwiD/uiP/uiP/qbrLy4bwqA/+qM/+qO/BfpL5oYw6I/+6I/+6G+H/o7PQjD0R3/0R3/0N1h/yWtHMPRHf/RHf/Q3Rn8JviMY+qM/+qM/+pukv2QvBEN/9Ed/9Ed/G/SXIDuCoT/6oz/6o795+ufeEQz90R/90R/9jdRf/HcEQ3/0R3/0R39T9RefHcHQH/3RH/3R32D9xWtHMPRHf/RHf/Q3W39xXQiG/uiP/uiP/sbrL9kLwdAf/dEf/dHfBv0lYyEY+qM/+qM/+luiv6QuBEN/9Ed/9Ed/e/SXtoVg6I/+6I/+6G+V/q0LwdAf/dEf/dHfNv1FpBz90T/ns/wnE68R0rCfr/0D+qO/z6NOTBvzCfqjf0uPTQJ6OwbDuj+gP/rL6QGA/jbq/9hkuKfTI+G1RvS3Tf+WAfAx+tujP+hTzn72WiP626B/+gBAf0P1fxT0qeBhsL4R/U3VP2UAoL9Z+j86BfSpJMMA/Y3R//QAQH9T9Md9iqCnNzSivwH6i0hi2oMfo7/u+pfa/cHDeqOejm1duyuiSYD+GuovCd8BgP7q6x8u/UDPYChkDGxsRH8d9fe7AkB/lfUPy33EpxDnQeokQH/19fccAOivrP5F0o/4VOp58PTGRvTXQn/3AYD+Cur/aA3uk2aT4KlNjeivsv4uAwD9VdO/YPpBn1QYBpljAP2V0T9zAKC/UvoXRj/uk4KToHUMoL9K+qcNAPRXR/9H8qcf90n9SfDU5kb0V0f/9gGA/oroD/1kwxhAfxX0bx0A6K+j/rhP+k6CJzc3BgYB/Uv2qEUSU8d+jP6x6w/9ZOMYeL0R/WPU30n4DAD0j0R/6CfGAPrHor/3FQD6K6Y/9JPBYyBtBqB/VPp7DAD0L73+0E+MAZcxgP4R6u82ANC/xPo/MhX6iTHgPQbeaED/aPTPGgDor4b+0E82j4En3mhA/wj0Tx8A6K+A/tBPjIG0GYD+JdM/ZQCgfyn158SfqJBLgS0N6F86/U8PAPSPW3/oJ8ZAHjMA/cPQX0QSU8d9jP4x6g/9xBjIbwagf0j6S8JtAKB/KPpz4k8U/qUA+oenv8sVAPpHoz/0E+V9KbC1Af1D1F9EkuiP/kQqlPP34t8GV6J/iPqnDQD0R38ixWfAvw+uRP+w9Je2l4DQv3j9oZ8orHK+HPT41gb0L57BJPqjP5GWlwLoXzSDSfRHfyItZ8CgSvQvhkFHJFEz7mP0L53+0E9UZP4vBz3+ZgP6S6Hb+ibRH/2J9L0USLsOQP88H3US/dGfyIQZgP75P+ok+qM/kQEzAP3zf9ROEv3Rn8iAGfCLgZXon5f+blcA6I/+RMbMAPT31j9rAKA/+hMZMwPQ31d/EUnUjP8Y/YvXH/qJIs7n46E/fasB/XPqn3IFgP7oT2TKpYDr+wHon32DSfRHfyIDZ8D3K9HfX39xXQiG/sH1JyJla5sB6O9+g9kLwdBfvB8cp/9EGl0EoL+//uK+IQz6p/xjXvwh0ncGtF4EoL/H30qiP/oTGTwDfvn9SvT3+ltJ9Ed/IsNnwO2V6O/6t5Loj/5E1s0A9G8ZAOgv3g8O/YmMmQHon/1Xkuif/Y+9Tv/Rn0jfGdB6EYD+Kf9SEv0D6k9EupfxQpDl+kvwHcHQn9N/It0vAkTkl9WV6N/2R8mCHrZdr/ujP5FJMwD92/4omf/DNlZ/XvonsmEGnL4IsF1/jwGA/kRkdLOq81ghbKr+4r8jGPpz+k9k5EWAiMyqrrJcf/HZEcyi1/0ThTx7iEj3GWC5/ukDwFb9H6nhpX8iG2fArNuqbNZfXBeCce5PRDZmmf6SvRDMNv05/SfiIsBO/SVjIRj6oz+RjTPASv3TFoLxyg8RWZ5V+ovLfgDW6M/pPxEXAa0XAbdWWai/ZO4HwLk/EXHub4f+krYfgE36c/pPxEVAar+6tco2/Z2shWDoT0R2zwBr9Jf0hWC88kNEdmeT/ikDwBr9Of0nIs+LgFuq7NH/9ACwRn+HJz4RFXRZYJ7+IpK0Sv9HOf0norwuAszVP9COYJz7ExHn/ubpLzl3BDNJf07/iSiPiwDT9Rf/HcE49ycizv1N1V98dgQzTH9O/4koj4uAAVXG6y9eO4Jx7k9EZLb+4rojmIH6J/Ib/kTERYDx+kv2jmBG6v/olGt4lhNRXj0zINi3A2mrv2TsCGbPuT+n/0QUVAND9ZfUHcFM1Z/TfyIq/CLAXP3bF4JZde7P6T8RFW+C7vqL+4YwputPRFRkBugvIuVm62/k6z+XXnLx7z7YqvVD+Pzzg337DWxuPo4jIlJ9282rX16s9UN4dc36qbV/b+TReebmqke3/d5I/R3/lcCmnvvz+k/snXfeuSNH3MPPoaWZM6bwQ1ChgDIYo7/4rAQ2QH/e/kU99bvool5D7xnCz0HxiwAj9RevlcCmnvtz+q9ON/b/bt++VfwcaqdNLCsr4+egxUWAYfqL60pgg/UnpXrI+ouAjh07Tp40lmeCFpmnv2SvBDZGf17/Ub/77hve45yzbf4JPHD/CMt/ArqU+iqQMfpLxkpg48/9ef1HrfPfiorJk60+/+WNEAXLTwmd9ZfUlcDG608KVjvV3lfAbxlw4w3X9+E5oHGa6++3JaTW+vP6jy7Z/BkYTv/16tmbqgzTX7y2hDTy3J/XfxR1cPpkCx91r17nDx92N0dfzXJbYYT+7gNAe/15XUirqqsH9LnOuiu22qkTy8v59KeemaK/ywBAf4q+GZZdBHSsqJgyZRzHHf3j1T9zAJih/6OTeQNAsx4cc2+3bmfZ83jvu294zx7ncNy1K/NtAM31TxsAZujvtQ8wbwCoXOfOnSdOGG3P42UFnPoF/V4gnfVvHwBm60/qVzttUjKZtOGR3nTj9/gODDPSXf/WAYD+FHtXXH7pnXcMsuL0f2YNhxv9VdBfRJKG6f+Y2xsAvP6jRTZ8Lv78888bMfyHHGstcnXj2RurjNHf8VkIxrk/RdzfDb79yiuvMPsxTqsZ36FDOceac38V9BevhWDoT9GXSCRm1E4y+AFWVHSYWjOeA23Ek9UE/SWvHcHQn0rd+HEPdOlyhqmPbtTIoeee25OjjP6K6C/BdwTTQv/HWAGgeWee2XXcg/eZ+uj48h8z+nX/KjP0l4A7gml97s87wHo1Y7qZSvbr17dfv74cX73KQw8N9ZcgO4Jpoz9fAmFEV1995aCB1eY9LhZ/mZye+os4SfQn1Zo5w7SvBjr33J73jhzKkUV/pfQX/x3B0J9i6e67fnDpJReb9IimTZ1QUdGBI4v+SukvPjuCoT/FVTKZrK2daMzD6dChfCrf/Yn+6unvuSOYjvo/Nok1wOY0acKYTp06mfFYRo645/zzz+OYapqrIb/uf70B+ov7hjCc+1PcnX1299EPjDDjsfDpTxvSUX+XAYD+pEhmfB60b9+qm278HkcT/RXUP3MAoD+p0/VV190y4EbdH8XDfPcn+quqf9oAQH9SLd1fPOnZ45xRo4ZxHNFfTf3bBwD6k4INH3b3BRdo/PZpTc34jhUVHEf0V1P/1gFggv4MBhMrLy+bVjOBO0/oXwr9RSRphv58Laip1UwZp+kSquHD7u7V63yOoOHprL/jsxBML/1/MpFFAGam75cosPWjMblK8h/9rtddf8lrRzDO/SmWdHwr+Ibr+wy4uT/HjssClfWX4DuCoT/FVf9+fb/73esZWoT+4eovAXcEQ3+KN72+S7nHOWc/cP8Ijhr6K66/BNkRDP0p9kaNGtazxzm63NvJk8d27NiRo4b+iusvOXcEQ39SoY4VFVM0+ULNsrKy2qkTOWTor77+4r8jGPqTOk2rmVBeXqb+/Rw2dMhFF/XieKG/+vqnDAD0J7W78MILht4zRP37OXMGn/5Efz30F68dwTTTn2XAdqT+94NW9rn2tltv4kihvxb6i+tCMPQnNau+7ebKPteqfA9Z/IX+GunvshAM/UntiwB194s3aRMbyitN9ReX/QDQnxRuzOiR3bt3U/O+TZ74oDHbWJIN+kvmfgDoT2rXuXPniRNGK3jHysrKTNrInmzQX9L2A0B/0qHaaZOSyaRq9+qHd99xycUXcXTQXyP9pX0/APQnTbr8skuG3DlYtXv1EF/+Y3ka6i+t+wGgP2mVal+1dt21V99++y0cF/TXS3/HYyGYZvqzOsy2Bg+q7t37OwwkQv9i9Be3hWAa6s9lgW2/cYnEjNpJityZbt3OenDMvRwU9NdOf8laCIb+pEfjxz3QtWsXFe7J5IkPdu7cmSOC/trpn7EQDP2pwD79476Ib7Fr1y5jH7wv9geeTCZr47gWif4HTgUMBsX1l5R1AOhPhVf33AvR3+jM6ZMTiZifBHfd9XeXXXpxxDf6xZdfvfzKWp516F+k/m0DAP2pqLZseWfXrv+L+EavuurKQQOr433gsXz6c8GCpc1NzTzr0L9I/VsGAPpTsTmOM2fewlguAmJ81FdfHcMEOnHi5HPzF/OUQ//i9Rf/HcHQn4K39MWVR478LeIbjeUVmPbxE8fp/9p1G//0pwM839C/eP3FZ0cw9Ke8OnLkb0uWvhTxjcb1HqyInHXWmWPHxPAu9Jy5C3iyoX8o+ovXjmC66c9SMCWaM2+h40R9LCaOHx3Ld3BOnDC6S5czIr7R3zf84bf/9T7PNPQPRX9x3RFMP/25LFCj3bv3bNn6TsQ3evbZ3ceMHhn1r3wiMb02hrcfOP1H/xD1l+wdwdCftBMq+tfih9w5+IrLL434Rg8d+nrFS6/yHEP/sPTP3BEM/anINm3euufTvRHfaGWfa2+9JdKdeGPZ+nHhomXHjh3jOaZa+uov7hvCoD8V/MvgOPPq4vg8aIQXAb17f2fwoKg//Xny5Mm6ukU8wdA/RP3FZUMY9KfiWrR4xdGj30Z8o8OG3tWr1/kRDZs4ViBv2PjGvs/28+xC/xD1l8wNYdCfiu7w4W+WLlsZ8Y2Wl5dNq5kQwQ2deWbXcWPvj/6n+ps583lqaZBW+kvahjDoTyE1N45VwTVTxlVUdCj1rcTyLaQf7fzknXf+i+cV+oerv+OzEEwj/VkFoFo7d+566+33Ir7Rnj17jBo5tLS/4DHtQ8CnP9G/FPqL10Iw9Kcimz3HwM+D3vGDgVdeeUXED+qvfz28bPnLPKPQP3T9xXUhmH7686KQem3Y+MbefZ9FfKP9+vXt16+vvgPGtVjeVCcb9JfshWDoT6F06tSpWD62WLrvB73iisvu+MHAGH6Mcey1QDbon7kQDP0pxF5YvDz6hUuj7h3Ws2ePUvyXH5oxJfpPf8aysI4s0V/EZwCgPxXXoUNfL1+xOuIbrajoUDNlXOj/2S5dzhg/7oHof4a8/atjuujvPQDQn7T1a1rNhPLysnD/m+PG3n/mmV0jfiCffLJ765vv8ixC/xLp7zEA0J9CqqHxo3ff2xbxjfbqdf6woXeFeaGfSMSy9VgsX69N9ujvNgDQn/S/CAj34zqDB1VfddWVET+Eb7458uKyVTx/0L90+ovrlpDoTyG27rVN+/f/OeIbvfWWmyr7XKvmOAnYkqUvRb/FJlmlv2SvBEZ/CreTJ0/WPR/H50FDUvvyyy4ZcufgqDVxnLl1fPoT/Uurv2SsBNZVfwaD2i1c+GJTU1PENzpm9Mju3bsV/9+ZMX1KMpmM+M6/seXt3bv38MxB/5LqL6krgdGfStSXXx1auWpNxDfaqVOnSRPGFPkfOeOMzhPG8+lPMlN/aVsJjP5U0mbHIVpt7aQiT97HjrmvW7ezIr7be/b8cfPrb/KcQf9S69+6Ehj9qdTt2NGw7f3tEd/oZZdefNeQwcX8F2bMiOHTn3PrXuDTn5pOBL30l8z9ANCfzHpZo5i3ggd+/7Zrr7kq4jt89Oi3i5es4NmC/hHo7/gsBNNIf06WtOjVNesPHPg84hsdNLDwj/A/NDOGT38uXbby8OFveLagfwT6i9dCMPSn0Dt+/MRz8xdHfKMFb+Fy6SUX333XDyy5TiI79RfXhWDoTyVq/oKlzc3HI77RcWPvL2ATx+nTJ0X/6c8333r344938zxB/2j0l6BbQqI/hdHBg1+8vHpdxDfatWuXfL/Is3PnzsV/hLSAZnP6j/4R6i+BtoREf9L8JY4ZtZPy+ir/B8fcG8oisrzau++zjRu38AzRL231l9xbQmqhP58I0qft2+u3b6+P+EZ79/7O4EHVeQyMOL77c968F06dOsUzBP0j019ybAmJ/mTKRUDwz4NWVw/oc901Ed+9b7/99oXFy3luoH+U+vtuCYn+VJpeXr3u4MEvIr7RIXcOvvyyS4L8mw/PrIn+Z7J8xeqvv/4rzw0D0kh/ESeJ/hRxzc3H5y9YGvGNJpPJ2mm5Pw968cUX/vDuO6L/mcydt5AnBvpHrL94LQRDfyppz81ffPz4iYhvdOKE0Z07d/b/d2qnTSwrK4v4jr373raGxo94VqB/xPqL60Iw9KdSd+DA56+uWR/xjXbv3m3M6JE+/0KnTp0mTxob/U9j9pz5PCXQP3r9JXshGPpTNCn4VvDoB0acc3b3iO/S/v1/fm39Zp4P6B+9/pKxEAz9KbK2vb99x46GiG+0z3XX3HbrTV5/OmN6DF/+U/fcopMnT/J8QP/o9ZfUhWDoT1G/9BHPRYD7h3xuu/Wm66uui/jONDU1LXzhRZ4J6B+L/tK2EExv/RkMerZy1ZovvzoU8Y0OvWfIhRdeEHwwlLSXVr4a/U+A0D9lAKA/xVRTU9PChVGf/5aXl02rmZDxDy+88IKh9wyJ/ifAd3/qneb6S8JrQxj0p0iqez6GV8CnTBnXsaIi9Z9MnzapvDzqT3/+97YPdnzYyHPAhsGgpv4eG8Lopj9fDKdv+/f/ed1rmyK+0Z49zhk1aljb/9uxomLy5Bg+/cnpP/rHq7/ktSMY+pMxDs5M+bq3++8f0eOcsyO+AwcOfL5m7QaOPvrHqL8E3xEM/alExbIO9nvfu6F/v74t//uhGTF8+jOWtdCE/hlv+gbaEQz9ycCLgBlTRGTAzf1vuKEy4ptubj7+/PwlHHf0j1d/CbIjGPpTqVu+YvWhQ19HfKP3jhx67rk9Z8Zx+v/yK2u/+OJLjjv6x6u/5NwRDP0pgo4dOxb9t+FXVHT4yWP/MHzY3TFc8fDdn+ivgP7ivyOYNvrzYVD9q6tbFP1+WNNqJnToUB7xjX4Qx55ohP7iPgDQnxRo777PNmx8w4ZHyqc/0V8R/T13BEN/ir7Zc8yX8eDBL15ZvY5jbWTa6S+u6wDQn2Lprbff27lzl9mP8fn5S5qbj3Os0V8F/V0GAPpTjJm9M+Lx4yee49Of6K+M/pkDAP0p3pYuW3n48DemPrpX16z/y18+5yijvyL6pw0A9KfYO3r028VLVpj66Hj7F/2V0r99AKA/KdLceQuj/zxoBO3Y0bDt/e0cX/RXR//WAYD+pE57Pt27+fU3zXtcv2Hnd1PTVn+Rlv0AdNefwWBW5r1U8uVXh1atWsORRX+l9Hd8FoJppD/fDGFYW7a+s3v3HpMe0YIFS5uamzmy6K+U/p4LwdCfYsxxHJO+LefEiZN1zy/isFo7GJTVXzx2BEN/irklS186cuRvZjyWda9t+tOfDnBM0V81/V0HAPpT/B058relL64047HMmcvbv+ivov7ZAwD9SRk35y10HO2Pc0PjR+/99n2OJvorqH/GAEB/Uqhdu/5v65vv6n/6z+Iv9FdU/9QBgP6kXLM1/+z8oUNfL1+xmuOI/mrq3zYA0J9UbPPrb+75dK++93/homXHjh3jOKK/mvq3DAD99WchmKGdOnVqXt1Cfe98XR2f/kR/dfUXr4Vg6E+KtGjxiqNHv9Xxnq/f8Pq+z/ZzBNFfWf3dF4KhP6nT4cPfvLh8lY73fDZv/9qUjvqL+4Yw+unPWwMmN3eufq8C7dy56+23f8uxQ3+V9ReXDWHQnxTro52faIcpn/5Ef/X1l8wNYdCflEyvl1P0fdmKrNJf0jaEQX9SNb3eUNX3jWuySn9p3xAG/UnhNPpIpdYfXaUC01N/ad0QBv1J+XRZVLVp81atF6+RPfo7rS8Baa6/w4dBLUiXr1Xg7V/010V/8d0RDP0JW/PLjC+wI0v099kRDP1JudT/amUzvsKawpoNiusv4jUA0J8UvQhQ9/tBTdrEhmzQ32MAoD+pmsrbK5q0jSXZoL/bAEB/UjhlN1g3bCN7skH/rAGA/qR8CxYsbWpuVu1ebdn6zu7dezg66K+R/ukDAP1Jh7786tCqVWtUu1d8+hP9tdM/ZQCgP+nTbxTbKnLPp3s3bd7KcUF/vfQX14Vg+unPYLCsHTsatr2/XZ37M5dPf6K/hvpL9kIw9CctUucll6NHv128ZAVHBP210z9zIRj6ky69umb9X/7yuQr3ZOmylYcPf8MRQX/t9BeX/QDQn3To+PETz81fosI9mcunPy1Oa/0lcz8A9Cd9en7+kubm4/Heh7fefm/nzl0cC/TXUX9J2w8A/UmrDh784pXV6+K9D7Pn8OlP0lV/ad8PAP1Jw+J9K3jvvs82bHyDo0Ca6u/4rwTWRX8+f2dtH2yv/93vdsR163V1i06dOsVRIE31F5+VwOhPWhTXfvHHjh17YfFyfv6kr/7itRJYM/15UcjiXn5l7cGDX0R/u8uWv3Lo0Nf8/Elf/SX4lpDoT2rW3Hx8/oKl0d8un/4k3fWXgFtCoj+p3HPzFx8/fiLKW3z3vW0NjR/xk0d/rfUPtCUk+pPiHTjw+Zq1G6K8Rb77k7x01Eh/ybklJPqTFkUp8v79f1732iZ+5qS7/uK/JST6ky7997YPdnzYGM1t1T2/6OTJk/zMSXf9xWdLSPQnLgKya2pqWrjwRX7aZID+4rUQDP1Ju15a+eqXXx0q9a2sXLUmglsh9I9AfxEnif5kRk1NTQtfKPm5+Wze/iVT9BeRcvQnY/qXf332X/71WX4OhP5B9JeMhWC66s9sICL0z1N/SV0Ihv5ERPbo374QDP2JiPJKd/3FfUMY9CciKvSyQBf9xWVDGPQnIrJAf8dnIZhG+rMlABGhf776S147gqE/EZEx+kvwHcHQn4jIJP0l4I5g6E9EZJj+EmRHMA305w1hIkL/PPWXnDuCoT8RkZH659gRDP2JiPJKI/3FZ0cw9CciMlh/8doRDP2JiMzWX1wXgqE/EZHx+kv2QjD0JyKyQX/JWAiG/kRElugvqQvB0J+IyB79pW0hmN76MxiICP3z1F9aFoKhPxFR3mmuvyRc9wPQUP+fr/1D9h9uXbuLpygRFZmrJD/eU6+7/o7PQjCN9Odb4YhI5csCNfUXr4Vg6E9EZLb+4rsjGPoTERmrv3jvCIb+REQm6y8eO4KhPxGR4fqL245geurPh0GJCP3z0V+ydgRDfyIiK/SX9B3B9Nb/5+tYCkBEIee3CEBz/VN3BOPcn4jIlnP/1B3B0J+IyC79WwYA+hMRFZWO+kv2QjCd9eejoUSE/kH1zxwARurP+8BEVFhB9NBX/7QBoL3+Cfn5a408ZYmopP3403oz9G8fAAboL7wGREQRprv+rQMA/YmIbNNfRMrRX7v27vusx3m9+Q20uVnP/OesZ/6TnwP6F6O/k/DaEEZb/X/m9jYA7wMTUb65rwH+tN4Y/SXAjmCc+xMRmXbu31IS/YmI8sgU/cV3RzA99U/kcTVHRJSfGAbpL947gmms/8/WsxqAiMLvR3+sN0l/8dgRzKhzfyKi0qan/uK2Ixj6ExGZr79k7Qhmsv68DUBEIVuhs/6SviOYOfrzNgARhZvLGwCa6y+uC8F45YeIyOxzf3FdCGaG/g4fBiWiggqkhBH6Zw4Ak/R/egOvAhFROKW9/mOK/mkDwOxzfyKiEDJI//YBYI/+vApERAX6YJb+rQPAVP15FYiIiq/19R/j9BeRpIWv/HARQET5yWCi/o7PQjAz9H96IxcBRFTc6b+h+ovXQjBDzv15Q5iIisxc/cVvRzCj9edVICLK1wTD9BcJvCWkvvrzKhARFdaP9tYbrL8E3BLSyFd+uAggooAaGKm/BNkS0gD9uQggooJP/03VX3JuCWnGub/DRQARFeSAwfqL/5aQZutPROSf2fqLz5aQRumfkKc2NXIRQEQBBfjR3nrj9RevLSEN05+IiHN/jwFgh/5cBBBRkN/9h/fW26C/ZK8E5tyfiMgG/SXhJK3Sn4sAIsrj9N9o/cVlQxjO/YmILNBfMjeEMV7/hDy1mYsAIk7/c53+W6C/pG0IY4H+RESc+7cPAAv15yKAiNN/z9N/a/R3fBaCGXzu74g8yQwgQn+79RevhWBm609EFAAZw/WX3FtCmqv/k69zEUDE6f/p03/79JccW0IafO7PG8JEZPG5f8tfzL0jmMH6cxFAxOn/w/vq7dRfcu4IZvy5PzOACP3t1F/8dwTjlR8isim79BefHcHs0Z+LACJO/y3UX7x2BLPr3D+R9/OGiHTX3/Jz/6wBYLH+T77RwAwgskr/lNN/S/WX7IVgVp77OyLyhPcMICLDQv+UAWC9/i1/xWsGcBFAZNLpP/qnDAD0L+5Ckog00t9dCyv1b18Ihv4tPbGFNwOITNb/9Ok/+rdcAaB/+h/5zAAi0jr0z/ijJPpn/y2vGcBFAJG+p//on/2ok+if+6fMDCDSXH8XLazXX7wWgqE/bwYQmaT/w/vq0T/7UefcEczec/8ntjIDiNDfWP0l145gFr/ykxAReZwZQIT+huovvjuC2a5/y7/PDCBCfyP1F+8dwdC/2GceEcWrf6YW6J/1R0n0z6m/z0UAESnbw/v+F/39H3US/YOc+z/+Ji8EEel0+o/+QR51Ev1z6t/6hjAzgAj9DdJfRBIjHm9E/+CP+t8HVfocqcHDevNrSRQj/eif16NOon9ej9rnOoBLASL010j/tgGA/nncf2YAEfoboH/LAED//B61JOSnbzEDiNBfb/0ldSEY+uf1FGEGEKG/1vpL20Iw9C/gKcIMIEJ/ffVvXQiG/gU/RZgBROivqf4ikhj+RAP6F/UUEfnFwEr/ZzAfDyUKnX70L1J/tw1h0D9P/SUhP327ocjnMRGhf8T6S+AdwdA/x/1nBhChv176S+ZLQOhfkP6p/eL7vBxEVFL6+YbncPSXADuCoX9+x/ufuRQgQn8d9JdcO4KhfyHH+5/fYQYQob/q+kvrS0DoH57+bf3y9sqcz3heDiIKeEqE/qHrLyKJ4U82oH/o+gcfA8wAQv8A9Av6h66/JLwHAPqHdby5FCAq7sQf/Uuiv+cVAPqHdrwTIiK/rK4M8vvAGCDoR//I9HcfAOgfrv7tlwLVXAoQ5XXij/4l1N9lAKB/ifRv+fdncSlA0I/+auifOQDQv6T6t/zfWdVVAX9bGANkG/3oH6X+aQMA/SPQv+2PZt3GGCDo96If/aPQv30AoH+U+rfFGCDoz6If/SPSv3UAoH8s+uc7AxgDZB796B+j/iKSGPZUA/rHpX/bH826lTFA9tG/tz7rVwP9o9PfSfgMAPSPSv+2f/VXjAGyh36XXw30j1R/7ysA9I9c/5bymgFMAtLLffRXSn+PAYD+Menf9ke/uoUxQObSj/5q6O82ANA/bv3bKmAMMAlIQffT6Ed/ZfTPGgDor4z+RY4BJgGp4H4m/eivkv7pAwD91dO/7Y9+NaCqmN9ehgFFiX5LP9pbn+tJjv5x6p8yANBfYf1T//1nmASkvPvBnuToH7P+pwcA+muiv4Q0BpgHFKL42fSjvxb6i0hi2NMN6K+X/ql/65mbq0KEgHmA+IW4/8d6Pw3QX1X9JeExANBfC/3bLwhCHQMMBqDPg35/DdBfYf3drwDQXy/9o5wERO3u59QA/dXWX0TK0d8Y/Z2EPPL+71v+97M3MQmolO6jv/76Zw4A9Nda/9TaJgHDgEJGH/1N0T9tAKC/Mfpn/MVH/idlGNzIMKAc/fjT+qI0QH9N9BdxytHfbP0zeuR/ft/2qH/dn2FA7eiHcy6I/vro33oFgP6W6J/xqP/pgw8z/vTX/a+HQiu431Mf9u8F+uunv4iUo7+d+rve4D9t/9D1r/xHPwaDztCX/PcC/bXU32l9DwD90d/tb7X9S//4uw9L8ahDepY7/n/LyedYp92l0H8vch9uJywH833U6G+h/iKSRH/0D8VB9Ed/9NdLf0lIEv3RH/3RH/0t1F/EawCgP/qjP/qjv9H6ewwA9Ed/9Ed/9Dddf7cBgP7oj/7oj/4W6J81ANAf/dEf/dHfDv3TBwD6oz/6oz/6W6N/ygBAf/RHf/RHf5v0Pz0A0B/90R/90d8y/SV7IRj6oz/6oz/626B/5kIw9Ed/9Ed/9LdEf0l9Exj90R/90R/97dG/fQCgP/qjP/qjv1X6tw4A9Ed/9Ed/9LdNfxFJoj/6oz/6o7+F+js+C8HQH/3RH/3R32D9xWshGPqjP/qjP/qbrb+4LgRDf/RHf/RHf+P1l2A7gqE/+qM/+qO/afoH2REM/dEf/dEf/Q3UX3LtCIb+6I/+6I/+ZuovvjuCoT/6oz/6o7+x+ov3jmDoj/7oj/7ob7L+4rEjGPqjP/qjP/obrr+4LQRDf/RHf/RHf/P1l6yFYOiP/uiP/uhvhf6SvhAM/dEf/dEf/W3RX1IWgqE/+qM/+qO/Rfq3LQRDf/RHf/RHf7v0b3kJCP3RH/3RH/2t019cNoRBf/RHf/RHfwv0l8wNYdAf/dEf/dHfDv0dj4Vg6I/+6I/+6G+4/pLXjmDoj/7oj/7ob4z+EnxHMPRHf/RHf/Q3SX8JuCMY+qM/+qM/+humvwTZEQz90R/90R/9zdM/945g6I/+6I/+6G+k/uK/Ixj6oz/6oz/6m6q/+OwIhv7oj/7oj/4G6y9eO4KhP/qjP/qjv9n6i+tCMPRHf/RHf/Q3Xn/JXgiG/uiP/uiP/jboLxkLwdAf/dEf/dHfEv0ldSEY+qM/+qM/+tujv7QtBEN/9Ed/9Ed/q/RvXQiG/uiP/uiP/rbpLy77AaA/+qM/+qO/Bfo7PgvB0B/90R/90d9g/cVrIRj6oz/6oz/6m62/5LUjGPqjP/qjP/obo78E3xEM/dEf/dEf/U3SXwLuCIb+6I/+6I/+hukvQXYEQ3/0R3/0R3/z9JecO4KhP/qjP/qjv5H659gRDP3RH/3RH/1N1V98dgRDf/RHf/RHf4P1F6+FYOiP/uiP/uhvtv7iuhAM/dEf/dEf/Y3XX7IXgqE/+qM/+qO/DfpLxkIw9Ed/9Ed/9LdEf0ldCIb+6I/+6I/+9ugvbQvB0B/90R/90d8q/aVlIRj6oz/6oz/626a/JOT/AZClCJ0kVYERAAAAAElFTkSuQmCC")

@app.get("/manifest.webmanifest")
def pwa_manifest():
    return JSONResponse({
        "id": "/", "name": "Mokivo Space", "short_name": "Mokivo",
        "description": "Private Instagram automation control center",
        "start_url": "/dashboard", "scope": "/", "display": "standalone",
        "orientation": "portrait", "background_color": "#080912", "theme_color": "#111322",
        "icons": [
            {"src": "/app-icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/app-icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"}
        ]
    }, headers={"Cache-Control": "public, max-age=86400"}, media_type="application/manifest+json")

@app.get("/app-icon-192.png")
def pwa_icon_192():
    return Response(_ICON_192, media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})

@app.get("/app-icon-512.png")
def pwa_icon_512():
    return Response(_ICON_512, media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})

@app.get("/service-worker.js")
def pwa_service_worker():
    worker = r'''const CACHE = "mokivo-shell-v1";
const OFFLINE = "/offline";
self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.add(OFFLINE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET" || new URL(request.url).origin !== self.location.origin) return;
  if (request.mode === "navigate") event.respondWith(fetch(request).catch(() => caches.match(OFFLINE)));
});
'''
    return Response(worker, media_type="application/javascript", headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})

@app.get("/offline", response_class=HTMLResponse)
def pwa_offline():
    return HTMLResponse('''<!doctype html><html lang="en"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#111322"><title>Mokivo Space · Offline</title><body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#080912;color:#f4f4ff;font:16px system-ui;text-align:center"><main style="padding:32px"><h1>Mokivo Space</h1><p style="color:#a7abc4">You're offline. Connect to the internet to use your dashboard.</p><button onclick="location.reload()" style="padding:12px 18px;border:0;border-radius:12px;background:#7665ff;color:white;font-weight:700">Try again</button></main></body></html>''')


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
    entries = payload.get("entry", []) if isinstance(payload, dict) else []
    print(f"[comment-debug] webhook_received object={payload.get('object') if isinstance(payload, dict) else 'invalid'} entries={len(entries)}", flush=True)
    for entry in entries:
        changes = entry.get("changes", []) if isinstance(entry, dict) else []
        print(f"[comment-debug] entry_received changes={len(changes)}", flush=True)
        for change in changes:
            field = change.get("field") if isinstance(change, dict) else None
            value = change.get("value", {}) if isinstance(change, dict) else {}
            if field == "comments":
                print(
                    f"[comment-debug] comment_event id_present={bool(value.get('id'))} "
                    f"text_present={bool(value.get('text'))} from_present={bool(value.get('from'))} "
                    f"media_present={bool(value.get('media'))}",
                    flush=True,
                )
                tasks.add_task(handle, entry.get("id"), value)
            else:
                print(f"[comment-debug] ignored_change field={field}", flush=True)
    return {"ok": True}


def handle(account_id, comment):
    comment_id = comment.get("id")
    comment_text = comment.get("text", "")
    user = comment.get("from", {}) or {}
    if not comment_id:
        print("[comment-debug] skipped reason=missing_comment_id", flush=True)
        return
    if str(user.get("id", "")) == str(account_id):
        print("[comment-debug] skipped reason=own_account_comment", flush=True)
        return
    active_rows, _ = db(
        "SELECT value FROM settings WHERE name=?",
        ("active_instagram_account_id",), True,
    )
    active_account_id = str(active_rows[0][0]) if active_rows and active_rows[0][0] else ""
    if active_account_id and str(account_id or "") != active_account_id:
        print("[comment-debug] skipped reason=non_active_account", flush=True)
        return
    if setting("paused") == "1":
        print("[comment-debug] skipped reason=bot_paused", flush=True)
        return
    print(
        f"[comment-debug] processing_comment text_present={bool(comment_text)} "
        f"author_id_present={bool(user.get('id'))}",
        flush=True,
    )
    media = comment.get("media", {}) or {}
    media_id = str(media.get("id", "")).strip()
    if media_id:
        post_rows, _ = db("SELECT enabled FROM post_controls WHERE post_id=?", (media_id,), True)
        if post_rows and int(post_rows[0][0]) == 0:
            print("[comment-debug] skipped reason=post_automation_disabled", flush=True)
            return
    _, inserted = db(
        "INSERT INTO logs(comment_id,username,text,status,dm_status,public_status) VALUES(?,?,?,?,?,?) ON CONFLICT(comment_id) DO NOTHING",
        (comment_id, user.get("username", "?"), comment_text, "processing", "pending", "off"),
    )
    if inserted == 0:
        print("[comment-debug] skipped reason=duplicate_comment", flush=True)
        return
    # Review comments before any DM or public reply.
    try:
        gate_held = app.state.mokivo_comment_gate(account_id, comment)
        print(f"[comment-debug] ai_gate_result held={bool(gate_held)}", flush=True)
        if gate_held:
            return
    except Exception as exc:
        print(f"[comment-debug] ai_gate_error type={type(exc).__name__}", flush=True)
        db("UPDATE logs SET status=?,dm_status=?,public_status=? WHERE comment_id=?",
           ("held: comment review error", "held: review error", "held: review error", comment_id))
        return
    
    rows, _ = db("SELECT keyword,message FROM campaigns WHERE active=1 ORDER BY id", fetch=True)
    matched = next(((keyword, message) for keyword, message in rows
                    if re.search(rf"(?<!\w){re.escape(keyword)}(?!\w)", comment_text, re.I)), None)

    # A post-specific rule takes priority over account-wide keyword campaigns.
    post_rule_rows, _ = db(
        "SELECT trigger_mode,keyword,message,enabled FROM post_dm_rules WHERE post_id=?",
        (media_id,), True,
    ) if media_id else ([], 0)
    post_rule = post_rule_rows[0] if post_rule_rows else None
    message = ""
    if post_rule and int(post_rule[3]) == 1:
        trigger_mode, rule_keyword, rule_message = post_rule[0], post_rule[1], post_rule[2]
        if trigger_mode == "all":
            message = rule_message
        elif trigger_mode == "keyword" and rule_keyword and re.search(
            rf"(?<!\w){re.escape(rule_keyword)}(?!\w)", comment_text, re.I
        ):
            message = rule_message
        dm_status = "skipped: post rule keyword not matched" if not message else "sending"
    else:
        message = matched[1] if matched else ""
        dm_status = "skipped: no keyword match" if not message else "sending"

    if message:
        try:
            response = httpx.post(
                f"{API}/{account_id}/messages",
                headers=AUTH,
                timeout=20,
                json={"recipient": {"comment_id": comment_id}, "message": {"text": message}}
            )
            dm_status = "sent" if response.is_success else f"failed: {response.text[:250]}"
        except httpx.HTTPError as exc:
            dm_status = f"failed: {type(exc).__name__}"

    public_status = "off"

    # Avoid duplicate replies if the AI comment agent already replied.
    if comment.get("_mokivo_public_reply_handled"):
        public_status = comment.get("_mokivo_public_reply_status", "handled")

    elif setting("public_replies") == "1":
        try:
            public = httpx.post(
                f"{API}/{comment_id}/replies",
                headers=AUTH,
                timeout=20,
                data={"message": setting("public_reply_message", "I've sent you a DM! Please check your inbox. 👋")}
            )
            public_status = "sent" if public.is_success else f"failed: {public.text[:250]}"
        except httpx.HTTPError as exc:
            public_status = f"failed: {type(exc).__name__}"

    db(
        "UPDATE logs SET status=?,dm_status=?,public_status=? WHERE comment_id=?",
        (f"DM: {dm_status} | Public: {public_status}", dm_status, public_status, comment_id)
    )

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, _: bool = Depends(require_admin)):
    return RedirectResponse("/jarvis", status_code=303)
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
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mokivo Space · Control Center</title><meta name="theme-color" content="#111322"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"><meta name="apple-mobile-web-app-title" content="Mokivo"><link rel="manifest" href="/manifest.webmanifest"><link rel="icon" type="image/png" sizes="192x192" href="/app-icon-192.png"><link rel="apple-touch-icon" href="/app-icon-192.png">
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
.nav-label{{padding:13px 12px 5px;color:#666d8e;font-size:9px;font-weight:900;letter-spacing:1.6px}}.nav{{display:flex;align-items:center;gap:11px;width:100%;text-align:left;border:1px solid transparent;background:transparent;padding:12px 13px;border-radius:12px;color:#a7abc4;font-weight:750;margin:3px 0;transition:background .2s,color .2s,border-color .2s,transform .2s}}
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

@media(max-width:850px){{.shell{{padding:18px 13px 42px}}.layout{{grid-template-columns:1fr;gap:12px}}aside{{position:sticky;top:0;z-index:5;display:flex;overflow-x:auto;gap:4px;padding:6px;background:#101322f2;scrollbar-width:none}}.nav-label{{display:none}}aside::-webkit-scrollbar{{display:none}}.nav{{flex:0 0 auto;white-space:nowrap;width:auto;padding:9px 11px;margin:0;font-size:12px}}.nav:hover{{transform:none}}.nav span{{width:22px;height:22px}}.hero{{padding:23px 20px}}.stats{{grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}}.campaign-grid{{grid-template-columns:1fr}}}}
@media(max-width:430px){{.shell{{padding:14px 10px 35px}}header{{margin-bottom:16px}}.logo{{width:42px;height:42px}}h1{{font-size:18px}}.status{{padding:8px 10px;font-size:10px}}.hero{{border-radius:19px;padding:20px 17px}}.stat{{padding:13px}}.stat-value{{font-size:25px}}.card{{padding:15px}}.section-head{{align-items:center}}}}
@media(prefers-reduced-motion:reduce){{*,*:before,*:after{{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}}}
/* Mokivo performance pass: keep interaction feedback, remove costly always-on effects. */
body:after,.shell:after{{animation:none!important;}}
aside{{backdrop-filter:none!important;-webkit-backdrop-filter:none!important;background:#101322;}}
.hero{{animation:fade-up .32s ease both!important;background-size:100% 100%!important;}}
.hero:before{{animation:none!important;}}
.hero:after{{animation:float 7s ease-in-out infinite!important;}}
.logo{{animation:none!important;}}
.stat-value{{animation:none!important;background:none!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)!important;}}
/* Animate the section once; don't animate every nested card on every tab switch. */
.section.active .card,.section.active .campaign,.post-card{{animation:none!important;}}
.section.active{{animation:section-in .18s ease-out both!important;}}
.card,.stat,.campaign,.post-card{{transition:transform .16s ease,border-color .16s ease,box-shadow .16s ease!important;}}
.metric-track span{{box-shadow:none!important;}}
@media(max-width:850px){{
  body:before{{opacity:.08;background-size:56px 56px;}}
  .hero:after{{animation:none!important;}}
  .stat,.card,.campaign,.post-card{{box-shadow:0 5px 18px #0002;}}
}}
@media(hover:none){{
  .stat:hover,.card:hover,.campaign:hover,.post-card:hover{{transform:none!important;box-shadow:0 5px 18px #0002!important;}}
  .post-cover{{transition:none!important;}}
}}
@media(prefers-reduced-motion:reduce){{*,*:before,*:after{{animation:none!important;transition:none!important;}}}} .module-frame{{display:block;width:100%;height:820px;min-height:720px;border:1px solid var(--line);border-radius:18px;background:transparent}}.module-section .section-head{{align-items:center}}.module-tag{{font-size:9px;letter-spacing:1.3px;font-weight:900;color:var(--cyan);border:1px solid #64d9e844;border-radius:30px;padding:6px 10px}}.module-section{{min-width:0}}
</style></head><body><div class="shell"><header><div class="brand"><div class="logo">M</div><div><h1>Mokivo Space</h1><div class="muted">Instagram automation · Control center</div></div></div><div class="status">● {'Paused' if paused else 'System running'}</div></header>
{f'<div class="notice">{esc(notice_text)}</div>' if notice_text else ''}
<div class="layout"><aside><div class="nav-label">WORKSPACE</div><button class="nav active" data-tab="overview"><span>◫</span>Overview</button><button class="nav" data-tab="dm"><span>✉</span>DM automation</button><button class="nav" data-tab="campaigns"><span>⌘</span>Campaigns</button><button class="nav" data-tab="posts"><span>▣</span>Post manager</button><button class="nav" data-tab="public"><span>↗</span>Public replies</button><button class="nav" data-tab="activity"><span>◷</span>Activity logs</button><div class="nav-label">GROWTH & AI</div><button class="nav" data-tab="script-studio" data-frame="1"><span>✦</span>Script Studio</button><button class="nav" data-tab="competitor-intel" data-frame="1"><span>◎</span>Competitor research</button><div class="nav-label">AUTOMATION</div><button class="nav" data-tab="comment-agent" data-frame="1"><span>◉</span>AI comments</button><button class="nav" data-tab="automation-center" data-frame="1"><span>⌁</span>Jarvis control</button><div class="nav-label">REPORTS</div><button class="nav" data-tab="analytics"><span>▥</span>Analytics</button></aside><main class="content">
<section id="overview" class="section active"><div class="hero"><small>MOKIVO SPACE / AUTOMATION</small><h2>Your Instagram, on autopilot.</h2><p>Manage comment-to-DM campaigns, public replies and automation activity.</p></div>
<div class="stats"><div class="stat"><div class="stat-label">COMMENTS TRACKED</div><div class="stat-value">{total}</div></div><div class="stat"><div class="stat-label">DMs SENT</div><div class="stat-value">{sent}</div></div><div class="stat"><div class="stat-label">PUBLIC REPLIES</div><div class="stat-value">{public_sent}</div></div><div class="stat"><div class="stat-label">FAILED ACTIONS</div><div class="stat-value">{failed}</div></div></div>
<div class="section-head"><h2>Quick controls</h2><span class="hint">Changes save instantly</span></div><div class="card"><div class="row"><div><div class="row-title">Automation master switch</div><div class="row-desc">Pause all comment automation without deleting campaigns.</div></div><form class="switch-form" method="post" action="/bot/toggle"><button class="switch {'on' if not paused else ''}" aria-label="Toggle bot" name="paused" value="{'1' if not paused else '0'}"></button></form></div><div class="row"><div><div class="row-title">Public replies</div><div class="row-desc">Optional public response alongside the DM flow.</div></div><form class="switch-form" method="post" action="/settings/public"><button class="switch {'on' if public else ''}" aria-label="Toggle public replies"></button></form></div></div></section>
<section id="dm" class="section"><div class="section-head"><h2>DM automation</h2><span class="hint">Keyword + fallback</span></div><div class="card"><div class="row-title">Choose how DMs are sent</div><div class="hint">Keyword campaign messages take priority. Unmatched comments get your custom fallback DM when Both is selected.</div><form method="post" action="/settings/dm"><div class="mode"><label><input type="radio" name="dm_mode" value="both" {'checked' if mode == 'both' else ''}>Both</label><label><input type="radio" name="dm_mode" value="keywords" {'checked' if mode == 'keywords' else ''}>Keywords only</label></div><label>Custom fallback DM<textarea name="default_dm" required>{html.escape(fallback)}</textarea></label><button class="primary">Save DM settings</button></form></div></section>
<section id="campaigns" class="section"><div class="section-head"><h2>Keyword campaigns</h2><span class="hint">{len(campaigns)} configured</span></div><div class="campaign-grid">{cards or '<div class="card">No campaigns yet.</div>'}</div><details class="card" style="margin-top:12px"><summary style="font-weight:800;cursor:pointer">＋ Add a campaign</summary><form method="post" action="/campaign/add"><label>Keyword<input name="keyword" maxlength="40" placeholder="e.g. DETAILS" required></label><label>DM message<textarea name="message" required placeholder="Write the message..."></textarea></label><button class="primary">Create campaign</button></form></details></section>
<section id="posts" class="section"><div class="section-head"><div><h2>Post manager</h2><span class="hint">Choose which posts can trigger automation.</span></div><div class="actions" style="margin:0"><button class="secondary" id="posts-refresh" type="button">↻ Refresh posts</button></div></div><div class="card"><div class="row"><div><div class="row-title">Post automation controls</div><div class="row-desc">Turn off individual reels or posts without affecting the rest of your account.</div></div><div class="actions" style="margin:0"><button class="secondary" id="posts-enable-all" type="button">Enable all</button><button class="secondary" id="posts-disable-all" type="button">Disable all</button></div></div></div><div id="posts-status" class="hint" role="status">Loading your recent Instagram posts…</div><div id="posts-grid" class="post-grid"></div><div class="hint" style="margin-top:10px">Showing up to 50 recent posts. Reel/video covers use Instagram's thumbnail when available.</div></section>
<section id="public" class="section"><div class="section-head"><h2>Public replies</h2><span class="hint">Optional feature</span></div><div class="card"><div class="row"><div><div class="row-title">Enable public replies</div><div class="row-desc">Independent of DM automation. Meta permissions and reply limits apply.</div></div><form class="switch-form" method="post" action="/settings/public"><button class="switch {'on' if public else ''}" aria-label="Toggle public replies"></button></form></div><form method="post" action="/settings/public-message"><label>Public reply text<textarea name="public_reply_message" required>{html.escape(public_message)}</textarea></label><button class="primary">Save public reply</button></form></div></section>
<section id="analytics" class="section"><div class="section-head"><h2>Analytics</h2><span class="hint">Lifetime bot activity</span></div><div class="card analytics-card"><div class="analytics-heading"><div><small class="eyebrow">PERFORMANCE SNAPSHOT</small><h3>Automation breakdown</h3></div><span class="live-chip">● BOT TOTALS</span></div><div class="metric-list">{analytics_rows}</div><p class="hint analytics-note">Bars show each count as a share of comments tracked, not a timeline. Post views, reach, likes and follower growth need a separate Instagram Insights API integration; this bot does not currently collect them.</p></div></section>
<section id="activity" class="section"><div class="section-head"><h2>Activity logs</h2><span class="hint">Latest 100 comments · UTC</span></div><div class="card table-wrap"><table><thead><tr><th>Time</th><th>Account</th><th>Comment</th><th>DM result</th><th>Public result</th></tr></thead><tbody>{log_rows or '<tr><td colspan="5">No activity yet.</td></tr>'}</tbody></table></div></section>
<section id="script-studio" class="section module-section"><div class="section-head"><div><h2>Script Studio & Reel Memory</h2><span class="hint">Scripts, strategy, Reel performance and learning.</span></div><span class="module-tag">CONTENT LAB</span></div><iframe id="script-studio-frame" class="module-frame" data-module data-src="/ai-studio" title="Mokivo Script Studio" loading="lazy"></iframe></section>
<section id="competitor-intel" class="section module-section"><div class="section-head"><div><h2>Competitor research</h2><span class="hint">Track public competitor signals and research content ideas.</span></div><span class="module-tag">RESEARCH</span></div><iframe id="competitor-intel-frame" class="module-frame" data-module data-src="/competitor-intel" title="Mokivo Competitor Research" loading="lazy"></iframe></section>
<section id="comment-agent" class="section module-section"><div class="section-head"><div><h2>AI comment manager</h2><span class="hint">Safe comment review, approvals and public replies.</span></div><span class="module-tag">ENGAGEMENT</span></div><iframe id="comment-agent-frame" class="module-frame" data-module data-src="/comments" title="Mokivo AI Comment Manager" loading="lazy"></iframe></section>
<section id="automation-center" class="section module-section"><div class="section-head"><div><h2>Jarvis control</h2><span class="hint">Scheduled account checks, Reel sync, competitor signals and recommendations.</span></div><span class="module-tag">AUTOMATION</span></div><iframe id="automation-center-frame" class="module-frame" data-module data-src="/automation" title="Mokivo Jarvis Automation" loading="lazy"></iframe></section>
</main></div></div>
<script>
(()=>{{
 if('serviceWorker' in navigator){{window.addEventListener('load',()=>navigator.serviceWorker.register('/service-worker.js').catch(()=>{{}}));}}
 const navs=[...document.querySelectorAll('.nav')],secs=[...document.querySelectorAll('.section')];
 const activate=(id)=>{{const safe=secs.some(s=>s.id===id)?id:'overview';navs.forEach(n=>n.classList.toggle('active',n.dataset.tab===safe));secs.forEach(s=>s.classList.toggle('active',s.id===safe));try{{sessionStorage.setItem('mokivo-tab',safe)}}catch(e){{}}}};
 const loadModule=id=>{{const frame=document.getElementById(id+'-frame');if(!frame||frame.dataset.loaded==='1')return;frame.dataset.loaded='1';frame.addEventListener('load',()=>{{try{{const doc=frame.contentDocument;const style=doc.createElement('style');style.textContent='html,body{{background:transparent!important}}body{{min-height:0!important;padding:8px!important}}body>.wrap{{max-width:none!important;margin:0!important;padding:8px 4px 24px!important}}body>.wrap>.top,body>.wrap>.brand,body>.wrap>div.row:first-child{{display:none!important}}';doc.head.appendChild(style);const resize=()=>{{frame.style.height=Math.max(760,Math.min(5000,doc.documentElement.scrollHeight+28))+'px'}};resize();if('ResizeObserver'in window)new ResizeObserver(resize).observe(doc.documentElement)}}catch(e){{frame.style.height='1400px'}}}});frame.src=frame.dataset.src}};
 navs.forEach(n=>n.addEventListener('click',()=>{{activate(n.dataset.tab);if(n.dataset.frame)loadModule(n.dataset.tab);if(n.dataset.tab==='posts'&&!postsLoaded)loadPosts()}}));
 let postsLoaded=false,postBusy=false;
 const postsGrid=document.getElementById('posts-grid'),postsStatus=document.getElementById('posts-status');
 const escHtml=v=>String(v??'').replace(/[&<>\"']/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}}[c]));
 async function postAction(path,body){{const r=await fetch(path,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(body||{{}})}});if(!r.ok){{let msg='Request failed';try{{msg=(await r.json()).detail||msg}}catch(e){{}}throw new Error(msg)}}return r.json()}}
 async function loadPosts(force=false){{if(postBusy)return;postBusy=true;postsStatus.textContent='Loading your Instagram posts…';postsStatus.classList.add('loading-pulse');if(force)postsGrid.innerHTML='';try{{const r=await fetch('/api/posts',{{cache:'no-store'}});const data=await r.json();if(!r.ok)throw new Error(data.detail||'Could not load posts');const items=data.posts||[];postsGrid.innerHTML=items.map((p,i)=>{{const cover=p.thumbnail_url||p.media_url||'';const caption=(p.caption||'No caption').trim();const date=p.published_at?new Date(p.published_at).toLocaleDateString():'';const type=(p.media_type||'POST')==='VIDEO'?'REEL / VIDEO':(p.media_type||'POST');return `<article class="card post-card" style="--i:${{i}}"><div class="post-cover-wrap">${{cover?`<img class="post-cover" src="${{escHtml(cover)}}" alt="Instagram post cover" loading="lazy" onerror="this.style.display='none'">`:`<div class="post-cover" style="display:grid;place-items:center;color:#a99cff">MOKIVO</div>`}}<span class="post-type">${{escHtml(type)}}</span></div><div class="post-body"><div class="post-caption">${{escHtml(caption.slice(0,105))}}${{caption.length>105?'…':''}}</div><div class="post-meta">${{escHtml(date)}} · ID ${{escHtml(String(p.post_id).slice(-7))}}</div><div class="post-controls"><span class="post-state ${{p.enabled?'on':'off'}}">${{p.enabled?'AUTOMATION ON':'AUTOMATION OFF'}}</span><button type="button" class="switch ${{p.enabled?'on':''}} post-toggle" data-id="${{escHtml(p.post_id)}}" data-enabled="${{p.enabled?'1':'0'}}" aria-label="Toggle automation for post"></button></div>${{p.permalink?`<a class="post-open" href="${{escHtml(p.permalink)}}" target="_blank" rel="noopener">Open on Instagram ↗</a>`:''}}</div></article>`}}).join('');postsStatus.classList.remove('loading-pulse');postsStatus.textContent=items.length?`Showing ${{items.length}} recent posts for @${{data.username||'your account'}}.`:'No posts were returned by Instagram.';postsLoaded=true}}catch(e){{postsStatus.classList.remove('loading-pulse');postsStatus.textContent='Could not load posts: '+e.message+' — check Instagram API permissions and try refresh.';postsLoaded=false}}finally{{postBusy=false}}}}
 postsGrid.addEventListener('click',async e=>{{const b=e.target.closest('.post-toggle');if(!b)return;const old=b.dataset.enabled==='1',id=b.dataset.id;b.disabled=true;try{{await postAction('/api/posts/'+encodeURIComponent(id)+'/toggle',{{enabled:!old}});await loadPosts(true)}}catch(err){{postsStatus.textContent='Could not save this post: '+err.message}}finally{{b.disabled=false}}}});
 document.getElementById('posts-refresh').addEventListener('click',()=>loadPosts(true));
 document.getElementById('posts-enable-all').addEventListener('click',async()=>{{try{{await postAction('/api/posts/bulk',{{enabled:true}});await loadPosts(true)}}catch(e){{postsStatus.textContent=e.message}}}});
 document.getElementById('posts-disable-all').addEventListener('click',async()=>{{if(!confirm('Disable automation on all posts?'))return;try{{await postAction('/api/posts/bulk',{{enabled:false}});await loadPosts(true)}}catch(e){{postsStatus.textContent=e.message}}}});
 let saved='overview';try{{saved=sessionStorage.getItem('mokivo-tab')||'overview'}}catch(e){{}}activate(saved);if(saved==='posts')loadPosts();if(document.querySelector('.nav[data-tab="'+saved+'"][data-frame]'))loadModule(saved);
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
    """Fetch recent media for the selected connected Instagram account and merge saved switches."""
    try:
        account_response = httpx.get(
            f"{API}/me/assigned_instagram_accounts", headers=AUTH,
            params={"fields": "id,username"}, timeout=20,
        )
        account_response.raise_for_status()
        accounts = account_response.json().get("data", [])
        if not accounts:
            raise HTTPException(404, "No assigned Instagram account was found. Reconnect the account first.")
        active_rows, _ = db(
            "SELECT value FROM settings WHERE name=?",
            ("active_instagram_account_id",), True,
        )
        active_id = str(active_rows[0][0]) if active_rows else ""
        account = next(
            (item for item in accounts if str(item.get("id")) == active_id),
            None,
        ) if active_id else accounts[0]
        if account is None:
            raise HTTPException(409, "The selected Instagram account is not available with the active Meta connection. Reconnect that account.")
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
    active_rows, _ = db(
        "SELECT value FROM settings WHERE name=?",
        ("active_instagram_account_id",), True,
    )
    active_account_id = str(active_rows[0][0]) if active_rows and active_rows[0][0] else ""
    if not active_account_id:
        raise HTTPException(409, "Select an active Instagram account before changing all posts.")
    db(
        "UPDATE post_controls SET enabled=?,updated_at=CURRENT_TIMESTAMP WHERE account_id=?",
        (1 if enabled else 0, active_account_id),
    )
    return {"ok": True, "enabled": enabled, "account_id": active_account_id}


@app.get("/api/jarvis/post-dm-rule")
def get_post_dm_rule(post_id: str, _: bool = Depends(require_admin)):
    post_id = str(post_id or "").strip()
    if not post_id or len(post_id) > 100:
        raise HTTPException(400, "A valid post_id is required.")
    rows, _ = db(
        "SELECT trigger_mode,keyword,message,enabled,updated_at FROM post_dm_rules WHERE post_id=?",
        (post_id,), True,
    )
    if not rows:
        return {"post_id": post_id, "configured": False, "enabled": False}
    r = rows[0]
    return {"post_id": post_id, "configured": True, "trigger_mode": r[0], "keyword": r[1],
            "message": r[2], "enabled": bool(r[3]), "updated_at": str(r[4] or "")}


@app.post("/api/jarvis/post-dm-rule")
async def save_post_dm_rule(request: Request, _: bool = Depends(require_admin)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Send valid JSON.")
    post_id = str(body.get("post_id") or "").strip()
    enabled = body.get("enabled", True)
    trigger_mode = str(body.get("trigger_mode") or "keyword").lower()
    keyword = str(body.get("keyword") or "").strip()
    message = str(body.get("message") or "").strip()
    if not post_id or len(post_id) > 100:
        raise HTTPException(400, "A valid post_id is required.")
    if not isinstance(enabled, bool):
        raise HTTPException(400, "enabled must be true or false.")
    if trigger_mode not in ("all", "keyword"):
        raise HTTPException(400, "trigger_mode must be all or keyword.")
    if enabled and not message:
        raise HTTPException(400, "A DM message is required before enabling this rule.")
    if trigger_mode == "keyword" and enabled and not keyword:
        raise HTTPException(400, "A keyword is required for keyword-triggered DMs.")
    if len(keyword) > 80 or len(message) > 1000:
        raise HTTPException(400, "Keyword or message is too long.")
    db(
        "INSERT INTO post_dm_rules(post_id,trigger_mode,keyword,message,enabled) VALUES(?,?,?,?,?) "
        "ON CONFLICT(post_id) DO UPDATE SET trigger_mode=excluded.trigger_mode,keyword=excluded.keyword,"
        "message=excluded.message,enabled=excluded.enabled,updated_at=CURRENT_TIMESTAMP",
        (post_id, trigger_mode, keyword, message, 1 if enabled else 0),
    )
    return {"ok": True, "post_id": post_id, "enabled": enabled, "trigger_mode": trigger_mode,
            "keyword": keyword, "message": message}


@app.get("/connect")
def connect(_: bool = Depends(require_admin)):
    found_response = httpx.get(f"{API}/me/assigned_instagram_accounts", headers=AUTH, params={"fields": "id,username"}, timeout=20)
    found_response.raise_for_status()
    found = found_response.json()
    for account in found.get("data", []):
        response = httpx.post(f"{API}/{account['id']}/subscribed_apps", headers=AUTH, data={"subscribed_fields": "comments"}, timeout=20)
        account["subscribe"] = response.json()
    return found


@app.get("/logs", response_class=HTMLResponse)
def logs(_: bool = Depends(require_admin)):
    rows, _ = db("SELECT at,username,text,status FROM logs ORDER BY at DESC LIMIT 50", fetch=True)
    items = "".join("<p>" + "<br>".join(html.escape(str(v)) for v in row) + "</p><hr>" for row in rows)
    return f'<meta name="viewport" content="width=device-width"><h2>Comment log (UTC)</h2>{items or "No matching comments yet."}'
