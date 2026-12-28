import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, Depends, HTTPException
from fastapi.testclient import TestClient

from security_center import _AUTH_FAILURES, _AUTH_LOCKOUTS, _BUCKETS, _LOCK, install_security_center


def test_security_center_protects_pages_and_reports_without_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("ADMIN_KEY", "do-not-return-this")
    monkeypatch.setenv("APP_SECRET", "never-return-this-secret")
    monkeypatch.setenv("GEMINI_API_KEY", "never-return-this-key")
    db_path = tmp_path / "security.sqlite3"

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

    def require_admin():
        return True

    app = FastAPI()
    install_security_center(app, db, require_admin)

    @app.get("/needs-auth")
    def needs_auth(_=Depends(lambda: (_ for _ in ()).throw(HTTPException(401, "no")))):
        return {"ok": True}

    @app.post("/write")
    def write(_=Depends(require_admin)):
        return {"ok": True}

    client = TestClient(app)
    page = client.get("/security")
    assert page.status_code == 200
    assert page.headers["x-content-type-options"] == "nosniff"
    assert page.headers["x-frame-options"] == "SAMEORIGIN"
    assert page.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"

    lab = client.get("/dev-lab")
    assert lab.status_code == 200
    assert "Nothing here executes code on the server" in lab.text

    overview = client.get("/api/security/overview")
    assert overview.status_code == 200
    overview_data = overview.json()
    assert any(check["name"] == "Admin route coverage" for check in overview_data["checks"])
    assert overview_data["runtime"]["Unexpected unprotected routes"] == 1
    body = overview.text
    assert "never-return-this-secret" not in body
    assert "never-return-this-key" not in body
    assert "do-not-return-this" not in body

    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404

    assert client.get("/needs-auth").status_code == 401
    assert client.post("/write").status_code == 403
    assert client.post("/write", headers={"origin": "https://attacker.example"}).status_code == 403
    assert client.post("/write", headers={"origin": "http://testserver", "sec-fetch-site": "cross-site"}).status_code == 403
    assert client.post("/write", headers={"origin": "http://testserver", "sec-fetch-site": "same-origin"}).status_code == 200
    assert client.post("/write", headers={"referer": "http://testserver/security"}).status_code == 200
    events = client.get("/api/security/events").json()["events"]
    assert any(event["event"] == "authentication_failed" for event in events)
    assert any(event["event"] == "csrf_blocked" for event in events)
    assert any(event["event"] == "state_change" for event in events)
    for _ in range(7):
        assert client.get("/needs-auth").status_code == 401
    locked = client.get("/security")
    assert locked.status_code == 429
    assert locked.headers["retry-after"] == "600"


def test_rate_limit_returns_429(tmp_path):
    db_path = tmp_path / "limits.sqlite3"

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

    with _LOCK:
        _BUCKETS.clear()
        _AUTH_FAILURES.clear()
        _AUTH_LOCKOUTS.clear()
    app = FastAPI()
    install_security_center(app, db, lambda: True)
    client = TestClient(app)
    statuses = [client.get("/security").status_code for _ in range(181)]
    assert statuses[-1] == 429
