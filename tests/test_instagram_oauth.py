import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI
from fastapi.testclient import TestClient

import instagram_oauth
from instagram_oauth import install_instagram_oauth


def test_switching_to_account_without_expiry_clears_previous_expiry(tmp_path, monkeypatch):
    monkeypatch.delenv("ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("TOKEN", raising=False)
    db_path = tmp_path / "oauth.sqlite3"

    def db(sql, args=(), fetch=False):
        connection = sqlite3.connect(db_path)
        try:
            cursor = connection.cursor()
            cursor.execute(sql, args)
            connection.commit()
            rows = cursor.fetchall() if fetch else []
            count = cursor.rowcount
            cursor.close()
            return rows, count
        finally:
            connection.close()

    db("CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
    app = FastAPI()
    install_instagram_oauth(app, db, lambda: True)

    now = time.time()
    db(
        "INSERT INTO instagram_accounts(account_id,username,name,access_token,expires_at,connected_at,updated_at) VALUES(?,?,?,?,?,?,?)",
        ("acct-no-expiry", "mokivo_test", "", "new-account-token", None, now, now),
    )
    db(
        "INSERT INTO settings(name,value) VALUES(?,?)",
        ("instagram_token_expires_at", str(int(now + 86400 * 30))),
    )

    with TestClient(app) as client:
        response = client.post("/instagram/accounts/acct-no-expiry/activate")

    assert response.status_code == 200
    assert response.json()["active_account_id"] == "acct-no-expiry"
    expiry, _ = db("SELECT value FROM settings WHERE name=?", ("instagram_token_expires_at",), True)
    token, _ = db("SELECT value FROM settings WHERE name=?", ("instagram_access_token",), True)
    assert expiry == []
    assert token[0][0] == "new-account-token"


def test_unknown_token_expiry_is_recovered_from_meta_debug_endpoint(tmp_path, monkeypatch):
    monkeypatch.delenv("ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("TOKEN", raising=False)
    monkeypatch.setenv("META_APP_ID", "test-app-id")
    monkeypatch.setenv("APP_SECRET", "test-app-secret")
    db_path = tmp_path / "debug-token.sqlite3"
    recovered_expiry = int(time.time()) + 45 * 86400

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"data": {"is_valid": True, "expires_at": recovered_expiry}}

    class FakeClient:
        def __init__(self, timeout):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url, params):
            assert url.endswith("/debug_token")
            assert params["input_token"] == "legacy-account-token"
            assert params["access_token"] == "test-app-id|test-app-secret"
            return FakeResponse()

    monkeypatch.setattr(instagram_oauth.httpx, "AsyncClient", FakeClient)

    def db(sql, args=(), fetch=False):
        connection = sqlite3.connect(db_path)
        try:
            cursor = connection.cursor()
            cursor.execute(sql, args)
            connection.commit()
            rows = cursor.fetchall() if fetch else []
            count = cursor.rowcount
            cursor.close()
            return rows, count
        finally:
            connection.close()

    db("CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
    db("INSERT INTO settings(name,value) VALUES(?,?)", ("instagram_access_token", "legacy-account-token"))
    app = FastAPI()
    install_instagram_oauth(app, db, lambda: True)
    now = time.time()
    db(
        "INSERT INTO instagram_accounts(account_id,username,name,access_token,expires_at,connected_at,updated_at) VALUES(?,?,?,?,?,?,?)",
        ("acct-legacy", "mokivo_test", "", "legacy-account-token", None, now, now),
    )

    response = TestClient(app).post("/instagram/refresh")

    assert response.status_code == 200
    assert response.json()["expires_at"] == recovered_expiry
    saved, _ = db("SELECT value FROM settings WHERE name=?", ("instagram_token_expires_at",), True)
    account, _ = db("SELECT expires_at FROM instagram_accounts WHERE account_id=?", ("acct-legacy",), True)
    assert int(saved[0][0]) == recovered_expiry
    assert int(account[0][0]) == recovered_expiry
