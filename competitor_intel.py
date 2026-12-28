"""Mokivo Competitor Intelligence + Claude provider extension.
Install with install_competitor_intel(app, db, require_admin) from main.py.
"""
import json
import os
import re
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

GRAPH_API = "https://graph.facebook.com/v26.0"

PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mokivo Competitor Intelligence</title>
<style>
:root{color-scheme:dark;--bg:#090609;--panel:#170d12;--line:#48202b;--muted:#bca9af;--text:#fff1f4;--accent:#e33456;--cyan:#ff8198;--green:#ff91a4}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 10% 0%,#25204b 0,transparent 40%),var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}.wrap{max-width:1000px;margin:auto;padding:25px 16px 60px}.brand{font-weight:800;margin-bottom:25px}.brand span{color:var(--cyan)}h1{font-size:clamp(29px,6vw,44px);line-height:1.1;margin:0 0 10px}.sub,.small{color:var(--muted)}.sub{margin:0 0 22px;max-width:760px}.panel{background:linear-gradient(145deg,rgba(24,31,49,.96),rgba(14,18,30,.97));border:1px solid var(--line);border-radius:17px;padding:17px;margin:14px 0}h2{font-size:17px;margin:0 0 13px}.row{display:flex;gap:9px;flex-wrap:wrap}input,select,textarea{background:#0b101c;color:var(--text);border:1px solid #30394e;border-radius:10px;padding:11px 12px;font:inherit;min-width:0}input{flex:1}textarea{width:100%;min-height:260px;resize:vertical}.btn{border:0;border-radius:10px;padding:11px 15px;font-weight:750;background:linear-gradient(100deg,var(--accent),var(--cyan));color:#0b0d17;cursor:pointer}.btn.alt{background:#202a3e;color:var(--text);border:1px solid #34405a}.btn:disabled{opacity:.5}.status{font-size:12px;color:var(--muted);min-height:20px;margin-top:8px}.account{border-top:1px solid var(--line);padding:13px 0}.accounthead{display:flex;justify-content:space-between;gap:10px;align-items:center}.account b{color:var(--cyan)}.post{padding:9px 11px;background:#0c1220;border:1px solid var(--line);border-radius:10px;margin:8px 0}.post a{color:var(--cyan);text-decoration:none}.stats{font-size:12px;color:var(--muted)}.error{color:#ff9b9b}.tag{font-size:11px;color:var(--green)}label{display:block;font-size:12px;color:var(--muted);margin:8px 0 5px}.note{font-size:12px;color:var(--muted);line-height:1.55}@media(max-width:600px){.wrap{padding-top:17px}.accounthead{align-items:flex-start}}
</style></head><body><main class="wrap"><div class="brand">MOKIVO <span>SPACE</span> / COMPETITOR INTELLIGENCE</div>
<h1>Study the niche.<br><span style="color:var(--cyan)">Create smarter content.</span></h1><p class="sub">Track public Instagram professional accounts in your niche. Mokivo reviews recent posts, available public engagement counts and your own Reel performance to prepare original scripts.</p>
<section class="panel"><h2>01 / Competitor accounts</h2><div class="row"><input id="username" maxlength="30" placeholder="Instagram username (without @)"><button class="btn" id="add">Add account</button><button class="btn alt" id="sync">Sync all</button></div><div class="status" id="status">Track up to 10 public professional accounts.</div><div id="accounts" class="small">Loading…</div></section>
<section class="panel"><h2>02 / Research + create a script</h2><label for="niche">Your niche / audience</label><input id="niche" style="width:100%" maxlength="250" placeholder="e.g. Hindi business tips for Indian small shop owners"><label for="topic">What should the Reel be about?</label><input id="topic" style="width:100%" maxlength="400" placeholder="e.g. 3 mistakes that stop local shops getting customers"><label for="provider">AI provider</label><select id="provider" style="width:100%"><option value="auto">Auto (Claude → Gemini → OpenRouter)</option><option value="claude">Claude</option><option value="gemini">Gemini</option><option value="openrouter">OpenRouter</option></select><button class="btn" id="generate" style="margin-top:12px">Research + create script</button><div class="status" id="genStatus"></div><textarea id="output" placeholder="Research findings and your original script will appear here." style="margin-top:10px"></textarea><div class="row" style="margin-top:9px"><button class="btn alt" id="copy">Copy script</button></div></section>
<p class="note">Instagram's official Business Discovery API does not provide unrestricted niche-wide creator search. Add usernames manually. Accounts generally need to be public professional accounts and eligible for Business Discovery. Competitors' private reach, saves, watch time and retention are not available. Public likes/comments may be missing for some accounts or posts. Never treat public likes as proof of reach or sales.</p>
</main><script>
const $=id=>document.getElementById(id);async function api(path,options={}){const r=await fetch(path,{...options,headers:{'Content-Type':'application/json',...(options.headers||{})}});let d={};try{d=await r.json()}catch{}if(!r.ok)throw new Error(d.detail||'Request failed ('+r.status+')');return d}
function el(tag,cls,txt){const x=document.createElement(tag);if(cls)x.className=cls;if(txt!==undefined)x.textContent=txt;return x}
async function load(){try{const d=await api('/api/competitors');const root=$('accounts');root.replaceChildren();if(!d.accounts.length){root.textContent='No competitor accounts added yet.';return}d.accounts.forEach(a=>{const box=el('div','account');const head=el('div','accounthead');const title=el('div');title.append(el('b','', '@'+a.username),el('div','stats',(a.name||'')+' · '+Number(a.followers||0).toLocaleString('en-IN')+' followers · '+Number(a.media_count||0).toLocaleString('en-IN')+' posts'));const actions=el('div','row');const sync=el('button','btn alt','Sync');sync.onclick=()=>syncOne(a.username);const del=el('button','btn alt','Remove');del.onclick=()=>remove(a.username);actions.append(sync,del);head.append(title,actions);box.append(head);(a.posts||[]).slice(0,8).forEach(p=>{const post=el('div','post');post.append(el('div','',(p.caption||'Instagram post').slice(0,220)),el('div','stats','Likes '+Number(p.likes||0).toLocaleString('en-IN')+' · Comments '+Number(p.comments||0).toLocaleString('en-IN')+' · '+(p.type||'POST')));if(p.permalink){const link=el('a','','Open post');link.href=p.permalink;link.target='_blank';link.rel='noopener';post.append(link)}box.append(post)});if(a.error)box.append(el('div','error',a.error));root.append(box)})}catch(e){$('accounts').textContent=e.message}}
async function syncOne(username){$('status').textContent='Syncing @'+username+'…';try{const d=await api('/api/competitors/sync',{method:'POST',body:JSON.stringify({username})});$('status').textContent=d.message;await load()}catch(e){$('status').textContent=e.message}}
$('add').onclick=async()=>{const username=$('username').value.trim().replace(/^@/,'');if(!username){$('status').textContent='Enter a username first.';return}try{const d=await api('/api/competitors',{method:'POST',body:JSON.stringify({username})});$('username').value='';$('status').textContent=d.message;await load()}catch(e){$('status').textContent=e.message}};
$('sync').onclick=async()=>{const b=$('sync');b.disabled=true;$('status').textContent='Syncing tracked accounts…';try{const d=await api('/api/competitors/sync-all',{method:'POST',body:'{}'});$('status').textContent=d.message;await load()}catch(e){$('status').textContent=e.message}finally{b.disabled=false}};
async function remove(username){if(!confirm('Remove @'+username+' from tracking?'))return;try{await api('/api/competitors/remove',{method:'POST',body:JSON.stringify({username})});await load()}catch(e){$('status').textContent=e.message}}
$('generate').onclick=async()=>{const topic=$('topic').value.trim();if(!topic){$('genStatus').textContent='Enter a topic first.';return}const b=$('generate');b.disabled=true;$('genStatus').textContent='Reviewing public competitor posts and your Reel performance…';try{const d=await api('/api/competitors/generate',{method:'POST',body:JSON.stringify({topic,niche:$('niche').value.trim(),provider:$('provider').value})});$('output').value=d.text;$('genStatus').textContent='Created with '+d.provider+' · '+d.competitor_posts+' public posts · '+d.own_reels+' of your tracked Reels.'}catch(e){$('genStatus').textContent=e.message}finally{b.disabled=false}};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('output').value);$('genStatus').textContent='Copied.'}catch(e){$('genStatus').textContent='Select the text and copy manually.'}};load();
</script></body></html>'''


def install_competitor_intel(app, db, require_admin):
    router = APIRouter()
    db("CREATE TABLE IF NOT EXISTS mokivo_competitors (username TEXT PRIMARY KEY, name TEXT, followers INTEGER DEFAULT 0, media_count INTEGER DEFAULT 0, posts_json TEXT NOT NULL DEFAULT '[]', error TEXT, synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")

    def get_token():
        return (os.getenv("TOKEN") or os.getenv("ACCESS_TOKEN") or "").strip()

    async def graph(client: httpx.AsyncClient, path: str, params: dict | None = None) -> dict:
        token = get_token()
        if not token:
            raise HTTPException(503, "Instagram access token is missing. Check the existing Render TOKEN / ACCESS_TOKEN setting.")
        response = await client.get(f"{GRAPH_API}/{path.lstrip('/')}", headers={"Authorization": f"Bearer {token}"}, params=params or {})
        try:
            body = response.json()
        except Exception:
            body = {}
        if response.status_code >= 400:
            message = body.get("error", {}).get("message", "Instagram API request failed.")
            raise HTTPException(502, str(message)[:450])
        return body

    def clean_username(value: Any) -> str:
        value = str(value or "").strip().lstrip("@").lower()
        if not re.fullmatch(r"[a-z0-9._]{1,30}", value):
            raise HTTPException(400, "Enter a valid Instagram username without spaces.")
        return value

    async def account_id(client: httpx.AsyncClient) -> str:
        data = await graph(client, "me/assigned_instagram_accounts", {"fields": "id,username"})
        accounts = data.get("data", [])
        if not accounts:
            raise HTTPException(404, "No connected Instagram professional account found.")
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
            raise HTTPException(409, "The selected Instagram account is not available with this Meta connection. Reconnect that account.")
        return str(account["id"])

    async def fetch_profile(client: httpx.AsyncClient, ig_id: str, handle: str) -> int:
        fields = f"business_discovery.username({handle}){{username,name,followers_count,media_count,media.limit(12){{id,caption,media_type,media_product_type,permalink,timestamp,like_count,comments_count}}}}"
        data = await graph(client, ig_id, {"fields": fields})
        profile = data.get("business_discovery")
        if not profile:
            raise HTTPException(404, f"Instagram did not return @{handle}. It may be private, personal, unavailable, or not eligible for Business Discovery.")
        posts = []
        for p in (profile.get("media") or {}).get("data", []):
            posts.append({"id": p.get("id"), "caption": p.get("caption", ""), "type": p.get("media_product_type") or p.get("media_type", "POST"), "permalink": p.get("permalink", ""), "timestamp": p.get("timestamp", ""), "likes": p.get("like_count", 0), "comments": p.get("comments_count", 0)})
        db("INSERT INTO mokivo_competitors(username,name,followers,media_count,posts_json,error,synced_at) VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(username) DO UPDATE SET name=excluded.name,followers=excluded.followers,media_count=excluded.media_count,posts_json=excluded.posts_json,error=NULL,synced_at=CURRENT_TIMESTAMP", (handle, profile.get("name") or "", int(profile.get("followers_count") or 0), int(profile.get("media_count") or 0), json.dumps(posts), None))
        return len(posts)

    def own_performance() -> tuple[str, int]:
        try:
            rows, _ = db("SELECT caption,metrics,script_id FROM ai_reel_memory ORDER BY published_at DESC LIMIT 30", fetch=True)
        except Exception:
            return "No own Reel performance memory is available yet.", 0
        lines = []
        for row in rows:
            try:
                metrics = json.loads(row[1] or "{}")
            except Exception:
                metrics = {}
            lines.append(f"- views={metrics.get('views', metrics.get('plays', 0))}; reach={metrics.get('reach', 0)}; likes={metrics.get('likes', 0)}; comments={metrics.get('comments', 0)}; shares={metrics.get('shares', 0)}; saves={metrics.get('saved', metrics.get('saves', 0))}; saved_script_match={bool(row[2])}; caption={(row[0] or '')[:170]}")
        return ("\n".join(lines) if lines else "No own Reel performance memory is available yet."), len(lines)

    def competitor_context() -> tuple[str, int]:
        rows, _ = db("SELECT username,name,followers,posts_json FROM mokivo_competitors ORDER BY followers DESC", fetch=True)
        lines, count = [], 0
        for row in rows:
            try:
                posts = json.loads(row[3] or "[]")
            except Exception:
                posts = []
            lines.append(f"Account @{row[0]} ({row[1] or 'name unavailable'}), followers={row[2] or 0}:")
            for post in posts[:12]:
                count += 1
                lines.append(f"  - likes={post.get('likes', 0)} comments={post.get('comments', 0)} type={post.get('type', '')} caption={(post.get('caption') or '')[:260]}")
        return "\n".join(lines)[:11000], count

    async def ask_claude(prompt: str) -> str:
        key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        if not key:
            raise HTTPException(503, "Claude is not connected yet. Add ANTHROPIC_API_KEY to the mokivo-ai-test Render environment.")
        model = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5-20250929").strip()
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post("https://api.anthropic.com/v1/messages", headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}, json={"model": model, "max_tokens": 2200, "temperature": 0.7, "messages": [{"role": "user", "content": prompt}]})
        try:
            body = response.json()
        except Exception:
            body = {}
        if response.status_code >= 400:
            message = body.get("error", {}).get("message", "Claude API request failed.")
            raise HTTPException(502, "Claude: " + str(message)[:300])
        content = body.get("content", [])
        answer = "\n".join(part.get("text", "") for part in content if part.get("type") == "text").strip()
        if not answer:
            raise HTTPException(502, "Claude returned an empty response.")
        return answer

    async def ask_gemini(prompt: str) -> str:
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key:
            raise HTTPException(503, "Gemini API key is not configured.")
        model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
        async with httpx.AsyncClient(timeout=35) as client:
            response = await client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"x-goog-api-key": key}, json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.7, "maxOutputTokens": 2200}})
        try:
            body = response.json()
        except Exception:
            body = {}
        if response.status_code >= 400:
            raise HTTPException(502, "Gemini: " + str(body.get("error", {}).get("message", "request failed"))[:250])
        parts = body.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        answer = "\n".join(part.get("text", "") for part in parts if part.get("text")).strip()
        if not answer:
            raise HTTPException(502, "Gemini returned an empty response.")
        return answer

    async def ask_openrouter(prompt: str) -> str:
        key = os.getenv("OPENROUTER_API_KEY", "").strip()
        if not key:
            raise HTTPException(503, "OpenRouter API key is not configured.")
        model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post("https://openrouter.ai/api/v1/chat/completions", headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "X-Title": "Mokivo Competitor Intelligence"}, json={"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.7, "max_tokens": 2200})
        try:
            body = response.json()
        except Exception:
            body = {}
        if response.status_code >= 400:
            raise HTTPException(502, "OpenRouter: " + str(body.get("error", {}).get("message", "request failed"))[:250])
        choices = body.get("choices", [])
        answer = choices[0].get("message", {}).get("content", "") if choices else ""
        if isinstance(answer, list):
            answer = "\n".join(x.get("text", "") for x in answer if isinstance(x, dict))
        if not str(answer).strip():
            raise HTTPException(502, "OpenRouter returned an empty response.")
        return str(answer).strip()

    @router.get("/competitor-intel", response_class=HTMLResponse)
    def page(_=Depends(require_admin)):
        return HTMLResponse(PAGE)

    @router.get("/api/competitors")
    def list_competitors(_=Depends(require_admin)):
        rows, _ = db("SELECT username,name,followers,media_count,posts_json,error,synced_at FROM mokivo_competitors ORDER BY username", fetch=True)
        accounts = []
        for row in rows:
            try:
                posts = json.loads(row[4] or "[]")
            except Exception:
                posts = []
            accounts.append({"username": row[0], "name": row[1], "followers": row[2] or 0, "media_count": row[3] or 0, "posts": posts, "error": row[5], "synced_at": str(row[6] or "")})
        return {"accounts": accounts}

    @router.post("/api/competitors")
    async def add_competitor(request: Request, _=Depends(require_admin)):
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(400, "Invalid JSON.")
        handle = clean_username(data.get("username"))
        count_rows, _ = db("SELECT COUNT(*) FROM mokivo_competitors", fetch=True)
        exists, _ = db("SELECT username FROM mokivo_competitors WHERE username=?", (handle,), fetch=True)
        if not exists and int(count_rows[0][0] or 0) >= 10:
            raise HTTPException(400, "You can track up to 10 accounts in this first version.")
        db("INSERT INTO mokivo_competitors(username) VALUES(?) ON CONFLICT(username) DO NOTHING", (handle,))
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                ig_id = await account_id(client)
                fetched = await fetch_profile(client, ig_id, handle)
            return {"ok": True, "message": f"Added @{handle} and fetched {fetched} recent posts."}
        except HTTPException as exc:
            db("UPDATE mokivo_competitors SET error=? WHERE username=?", (str(exc.detail)[:450], handle))
            raise

    @router.post("/api/competitors/sync")
    async def sync_competitor(request: Request, _=Depends(require_admin)):
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(400, "Invalid JSON.")
        handle = clean_username(data.get("username"))
        exists, _ = db("SELECT username FROM mokivo_competitors WHERE username=?", (handle,), fetch=True)
        if not exists:
            raise HTTPException(404, "Add this account before syncing.")
        async with httpx.AsyncClient(timeout=30) as client:
            ig_id = await account_id(client)
            fetched = await fetch_profile(client, ig_id, handle)
        return {"ok": True, "message": f"Updated @{handle}: {fetched} recent posts."}

    @router.post("/api/competitors/sync-all")
    async def sync_all(_=Depends(require_admin)):
        rows, _ = db("SELECT username FROM mokivo_competitors ORDER BY username", fetch=True)
        if not rows:
            return {"ok": True, "message": "Add at least one competitor username first."}
        success, failures = 0, []
        async with httpx.AsyncClient(timeout=30) as client:
            ig_id = await account_id(client)
            for row in rows:
                handle = row[0]
                try:
                    await fetch_profile(client, ig_id, handle)
                    success += 1
                except HTTPException as exc:
                    failures.append(f"@{handle}: {str(exc.detail)[:110]}")
                    db("UPDATE mokivo_competitors SET error=? WHERE username=?", (str(exc.detail)[:450], handle))
        message = f"Synced {success}/{len(rows)} accounts."
        if failures:
            message += " Issues: " + " | ".join(failures[:3])
        return {"ok": True, "message": message}

    @router.post("/api/competitors/remove")
    async def remove_competitor(request: Request, _=Depends(require_admin)):
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(400, "Invalid JSON.")
        handle = clean_username(data.get("username"))
        db("DELETE FROM mokivo_competitors WHERE username=?", (handle,))
        return {"ok": True}

    @router.post("/api/competitors/generate")
    async def generate(request: Request, _=Depends(require_admin)):
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(400, "Invalid JSON.")
        topic = str(data.get("topic", "")).strip()[:400]
        niche = str(data.get("niche", "")).strip()[:250]
        provider = str(data.get("provider", "auto")).lower()
        if not topic:
            raise HTTPException(400, "Enter a topic first.")
        if provider not in ("auto", "claude", "gemini", "openrouter"):
            raise HTTPException(400, "Unknown AI provider.")
        competitor_data, competitor_count = competitor_context()
        own_data, own_count = own_performance()
        prompt = ("You are Mokivo, an Instagram strategist. Analyze the supplied public competitor account data and the owner's own Reel performance. Identify repeated topics, hook styles, formats and calls to action only where evidence supports it. Public likes/comments do not reveal reach, watch time, saves or conversion. Do not assume high likes mean better performance without audience-size context. Never copy competitor captions or scripts: create a distinct original idea. Separate observed facts from hypotheses. Output: (1) concise research findings, (2) original Hindi/Hinglish Reel hook, (3) 20-35 second spoken script, (4) simple visual/action direction, (5) CTA, (6) one measurable test. State when the sample is too small.\n\n" + f"NICHE: {niche or 'Infer cautiously from examples'}\nTOPIC: {topic}\n\nPUBLIC COMPETITOR POSTS:\n{competitor_data or 'No competitor accounts have been synced yet.'}\n\nOWNER REEL PERFORMANCE:\n{own_data}")
        providers = {"claude": ask_claude, "gemini": ask_gemini, "openrouter": ask_openrouter}
        if provider == "auto":
            order = [name for name, key in (("claude", "ANTHROPIC_API_KEY"), ("gemini", "GEMINI_API_KEY"), ("openrouter", "OPENROUTER_API_KEY")) if os.getenv(key, "").strip()]
            if not order:
                raise HTTPException(503, "Connect an AI provider by adding ANTHROPIC_API_KEY, GEMINI_API_KEY or OPENROUTER_API_KEY in Render.")
        else:
            order = [provider]
        errors = []
        for name in order:
            try:
                answer = await providers[name](prompt)
                return JSONResponse({"text": answer, "provider": name.title(), "competitor_posts": competitor_count, "own_reels": own_count})
            except HTTPException as exc:
                errors.append(f"{name}: {exc.detail}")
                if provider != "auto":
                    raise
        raise HTTPException(502, "All configured AI providers failed. " + " | ".join(errors[:3]))

    app.include_router(router)
