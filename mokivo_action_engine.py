"""Mokivo Action Engine v1.

Installs a guarded action API alongside the existing Instagram bot.
Only documented Instagram Graph API actions are executable here.
Unsupported requests return explicit manual instructions instead of pretending.
"""
import hashlib
import json
import os

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

GRAPH = "https://graph.facebook.com/v26.0"

MANUAL_ACTIONS = {
    "edit_caption": {
        "label": "Edit an existing Instagram caption",
        "reason": "The connected Instagram Graph API does not provide a supported edit-caption operation for an already published media item.",
        "steps": [
            "Open Instagram and go to your profile.",
            "Open the Reel or post.",
            "Tap the three-dot menu and choose Edit.",
            "Update the caption and save.",
        ],
    },
    "pin_comment": {
        "label": "Pin an Instagram comment",
        "reason": "The connected Instagram Graph API does not expose a supported pin-comment operation.",
        "steps": [
            "Open the post or Reel in Instagram.",
            "Open its comments.",
            "Find the comment you want to pin.",
            "Use the comment menu and choose Pin, if Instagram offers it for that post.",
        ],
    },
    "change_account_setting": {
        "label": "Change an Instagram account setting",
        "reason": "Instagram does not expose a general-purpose API for changing arbitrary account settings. The exact setting must be checked individually.",
        "steps": [
            "Open Instagram and go to your profile.",
            "Open Settings and privacy.",
            "Find the requested setting and change it manually.",
        ],
    },
}


def install_action_engine(app, db, require_admin):
    router = APIRouter()
    pk = "SERIAL" if os.getenv("DATABASE_URL", "").strip() else "INTEGER"
    db(
        "CREATE TABLE IF NOT EXISTS mokivo_action_log ("
        "id " + pk + " PRIMARY KEY, action TEXT NOT NULL, target_id TEXT, "
        "status TEXT NOT NULL, request_json TEXT, result_json TEXT, "
        "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
    )
    db(
        "CREATE TABLE IF NOT EXISTS mokivo_action_settings "
        "(name TEXT PRIMARY KEY, value TEXT NOT NULL)"
    )
    db(
        "INSERT INTO mokivo_action_settings(name,value) VALUES(?,?) "
        "ON CONFLICT(name) DO NOTHING",
        ("enabled", "1"),
    )

    def get_token():
        rows, _ = db(
            "SELECT value FROM settings WHERE name=?",
            ("instagram_access_token",),
            True,
        )
        token = rows[0][0] if rows and rows[0][0] else ""
        return (token or os.getenv("ACCESS_TOKEN") or os.getenv("TOKEN") or "").strip()

    def log(action, target_id, status, request_data, result_data):
        db(
            "INSERT INTO mokivo_action_log(action,target_id,status,request_json,result_json) "
            "VALUES(?,?,?,?,?)",
            (
                action,
                str(target_id or "")[:120],
                status,
                json.dumps(request_data, ensure_ascii=False)[:3000],
                json.dumps(result_data, ensure_ascii=False)[:5000],
            ),
        )

    async def graph_post(path, data):
        token = get_token()
        if not token:
            raise RuntimeError(
                "Instagram is not connected or its token is unavailable. Reconnect Instagram in Mokivo."
            )
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(
                f"{GRAPH}/{path.lstrip('/')}",
                headers={"Authorization": f"Bearer {token}"},
                data=data,
            )
        try:
            body = response.json()
        except Exception:
            body = {}
        if response.status_code >= 400:
            error = body.get("error", {}) if isinstance(body, dict) else {}
            message = error.get("message") or "Instagram rejected this action."
            code = error.get("code")
            raise RuntimeError(
                f"Instagram API error{f' {code}' if code else ''}: {message}"[:450]
            )
        return body

    @router.get("/api/agent/capabilities")
    def capabilities(_: bool = Depends(require_admin)):
        token_ready = bool(get_token())
        rows, _ = db(
            "SELECT value FROM mokivo_action_settings WHERE name=?",
            ("enabled",),
            True,
        )
        enabled = bool(rows and rows[0][0] == "1")
        return {
            "agent_actions_enabled": enabled,
            "instagram_connected": token_ready,
            "supported_actions": [
                {
                    "action": "reply_to_comment",
                    "description": "Post a public reply to an Instagram comment.",
                    "requires": ["instagram_manage_comments", "comment_id", "message"],
                    "automatic": False,
                    "note": "Available for explicit authorized execution; automated reply policy will be added in the next phase.",
                },
                {
                    "action": "hide_comment",
                    "description": "Hide a comment on the connected professional account's media.",
                    "requires": ["instagram_manage_comments", "comment_id"],
                    "automatic": False,
                    "note": "Use only for clear spam or abusive content; automated classification is not enabled yet.",
                },
            ],
            "manual_only_actions": [
                {"action": key, "label": value["label"], "reason": value["reason"]}
                for key, value in MANUAL_ACTIONS.items()
            ],
        }

    @router.post("/api/agent/execute")
    async def execute(request: Request, _: bool = Depends(require_admin)):
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(400, "Send a valid JSON request.")
        action = str(body.get("action") or "").strip().lower()
        params = body.get("parameters") or {}
        if not isinstance(params, dict):
            raise HTTPException(400, "parameters must be an object.")

        rows, _ = db(
            "SELECT value FROM mokivo_action_settings WHERE name=?",
            ("enabled",),
            True,
        )
        if not rows or rows[0][0] != "1":
            result = {
                "status": "blocked",
                "message": "Mokivo's action engine is paused. Enable it before asking it to perform actions.",
            }
            log(action or "unknown", "", "blocked", body, result)
            return result

        if action in MANUAL_ACTIONS:
            manual = MANUAL_ACTIONS[action]
            result = {
                "status": "manual_required",
                "message": "I can't do that through Instagram's supported API. You need to do it manually.",
                "reason": manual["reason"],
                "steps": manual["steps"],
            }
            log(action, params.get("target_id") or params.get("media_id"), "manual_required", body, result)
            return result

        if action not in ("reply_to_comment", "hide_comment"):
            result = {
                "status": "unsupported",
                "message": "I don't have a verified tool for that action yet. I won't pretend it was completed.",
                "next_step": "Ask Mokivo to check whether this action can be supported, or perform it manually in Instagram.",
            }
            log(action or "unknown", "", "unsupported", body, result)
            return result

        comment_id = str(params.get("comment_id") or "").strip()
        if not comment_id or len(comment_id) > 120:
            raise HTTPException(400, "A valid comment_id is required.")

        if action == "reply_to_comment":
            message = str(params.get("message") or "").strip()
            if not message or len(message) > 1000:
                raise HTTPException(400, "A reply message of 1–1000 characters is required.")
            fingerprint = hashlib.sha256(
                f"{comment_id}|{message}".encode("utf-8")
            ).hexdigest()
            prior, _ = db(
                "SELECT status FROM mokivo_action_log "
                "WHERE action=? AND target_id=? AND request_json LIKE ? "
                "ORDER BY id DESC LIMIT 1",
                ("reply_to_comment", comment_id, f"%{fingerprint}%"),
                True,
            )
            if prior and prior[0][0] == "success":
                return {
                    "status": "already_done",
                    "message": "Mokivo already sent this exact reply to that comment. It did not send a duplicate.",
                }
            request_data = {
                "action": action,
                "comment_id": comment_id,
                "message": message,
                "fingerprint": fingerprint,
            }
            try:
                response = await graph_post(f"{comment_id}/replies", {"message": message})
                result = {
                    "status": "success",
                    "message": "Reply successfully sent to Instagram.",
                    "instagram_response": response,
                }
                log(action, comment_id, "success", request_data, result)
                return result
            except Exception as exc:
                result = {"status": "failed", "message": str(exc)[:450]}
                log(action, comment_id, "failed", request_data, result)
                return result

        request_data = {"action": action, "comment_id": comment_id, "hide": "true"}
        try:
            response = await graph_post(comment_id, {"hide": "true"})
            result = {
                "status": "success",
                "message": "Instagram accepted the request to hide this comment.",
                "instagram_response": response,
            }
            log(action, comment_id, "success", request_data, result)
            return result
        except Exception as exc:
            result = {"status": "failed", "message": str(exc)[:450]}
            log(action, comment_id, "failed", request_data, result)
            return result

    @router.get("/api/agent/actions")
    def action_history(_: bool = Depends(require_admin)):
        rows, _ = db(
            "SELECT id,action,target_id,status,result_json,created_at "
            "FROM mokivo_action_log ORDER BY id DESC LIMIT 50",
            fetch=True,
        )
        history = []
        for row in rows:
            try:
                result = json.loads(row[4] or "{}")
            except Exception:
                result = {}
            history.append({
                "id": row[0],
                "action": row[1],
                "target_id": row[2],
                "status": row[3],
                "message": result.get("message", ""),
                "created_at": str(row[5] or ""),
            })
        return {"actions": history}

    @router.post("/api/agent/settings")
    async def action_settings(request: Request, _: bool = Depends(require_admin)):
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(400, "Send a valid JSON request.")
        enabled = body.get("enabled")
        if not isinstance(enabled, bool):
            raise HTTPException(400, "enabled must be true or false.")
        db(
            "INSERT INTO mokivo_action_settings(name,value) VALUES(?,?) "
            "ON CONFLICT(name) DO UPDATE SET value=excluded.value",
            ("enabled", "1" if enabled else "0"),
        )
        return {"ok": True, "agent_actions_enabled": enabled}

    app.include_router(router)
