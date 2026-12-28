"""Mokivo Automation Engine: background account monitoring and approval queue."""
import json, os, time, re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
import httpx

GRAPH = "https://graph.facebook.com/v26.0"

PAGE = r'''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mokivo Automation</title><style>
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 15% -10%,#65172b66,transparent 42%),#090609;color:#fff1f4;font:15px system-ui;padding:18px}.wrap{max-width:900px;margin:auto}.muted{color:#bca9af}.panel{background:#170d12;border:1px solid #48202b;border-radius:16px;padding:16px;margin:14px 0}h1{font-size:30px;margin:8px 0}h2{font-size:17px;margin:0 0 12px}.row{display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}.btn{background:linear-gradient(110deg,#70152b,#dc2c4f,#70152b);background-size:220% 220%;animation:flow 7s ease infinite;color:#fff;border:1px solid #8d2941;border-radius:10px;padding:11px 15px;font-weight:700}.btn.alt{background:#29131d;color:#fff;border-color:#552638}.pill{border:1px solid #552638;border-radius:20px;padding:5px 10px;font-size:12px}.item{border-top:1px solid #48202b;padding:12px 0}.item:first-child{border:0}.small{font-size:12px}.good{color:#ff91a4}.warn{color:#ffd18a}button{cursor:pointer}@keyframes flow{0%,100%{background-position:0% 50%}50%{background-position:100% 50%}}@media(prefers-reduced-motion:reduce){.btn{animation:none}}
</style></head><body><main class="wrap"><div class="row"><div class="pill">MOKIVO SPACE / AUTOMATION ENGINE</div><a class="muted" href="/dashboard">Dashboard</a></div><h1>Your Instagram manager</h1><p class="muted">Background monitoring, account intelligence and a safe action queue. Publishing, deletion and sensitive account changes remain approval-only.</p>
<section class="panel"><div class="row"><div><h2>Automation status</h2><div id="state" class="muted">Loading…</div></div><button id="toggle" class="btn">…</button></div><p class="small muted">When enabled, the scheduled worker checks your connected account even when this dashboard is closed.</p><button id="run" class="btn alt">Run checks now</button><span id="msg" class="small muted"></span></section>
<section class="panel"><h2>Latest account health</h2><div id="health" class="muted">Loading…</div></section><section class="panel"><h2>AI decisions & recommendations</h2><div id="decisions" class="muted">No decisions yet.</div></section><section class="panel"><h2>Approval queue</h2><div id="approvals" class="muted">No pending approvals.</div></section><section class="panel"><h2>Recent automation runs</h2><div id="runs" class="muted">No runs yet.</div></section>
</main><script>
const $=x=>document.getElementById(x);let enabled=false;async function api(p,o={}){let r=await fetch(p,{...o,headers:{'Content-Type':'application/json',...(o.headers||{})}});let d={};try{d=await r.json()}catch{}if(!r.ok)throw Error(d.detail||'Request failed');return d}
function list(el,items,empty){el.replaceChildren();if(!items.length){el.textContent=empty;return}items.forEach(v=>{let d=document.createElement('div');d.className='item';let b=document.createElement('b');b.textContent=v.title||v.status||'Task';let p=document.createElement('div');p.className='small muted';p.textContent=v.detail||v.message||v.created_at||'';d.append(b,p);el.append(d)})}
async function load(){try{let d=await api('/api/automation/status');enabled=d.enabled;$('state').textContent=enabled?'Enabled · background checks are scheduled':'Paused · background checks are off';$('state').className=enabled?'good':'warn';$('toggle').textContent=enabled?'Pause automation':'Enable automation';$('health').textContent=d.health||'No account check yet.';list($('decisions'),d.decisions,'No recommendations yet.');list($('approvals'),d.approvals,'No pending approvals.');list($('runs'),d.runs,'No runs yet.')}catch(e){$('msg').textContent=e.message}}
$('toggle').onclick=async()=>{try{await api('/api/automation/settings',{method:'POST',body:JSON.stringify({enabled:!enabled})});await load()}catch(e){$('msg').textContent=e.message}};
$('run').onclick=async()=>{ $('run').disabled=true;$('msg').textContent='Running checks…';try{let d=await api('/api/automation/run',{method:'POST',body:'{}'});$('msg').textContent=d.message;await load()}catch(e){$('msg').textContent=e.message}finally{$('run').disabled=false}};load();
</script></body></html>'''


def install_automation_engine(app, db, require_admin):
    router = APIRouter()
    db("CREATE TABLE IF NOT EXISTS mokivo_automation_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
    pk = "SERIAL" if os.getenv("DATABASE_URL", "").strip() else "INTEGER"
    db("CREATE TABLE IF NOT EXISTS mokivo_automation_runs (id " + pk + " PRIMARY KEY, status TEXT NOT NULL, summary TEXT, detail TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    db("CREATE TABLE IF NOT EXISTS mokivo_automation_decisions (id " + pk + " PRIMARY KEY, title TEXT NOT NULL, detail TEXT NOT NULL, priority TEXT DEFAULT 'normal', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    db("CREATE TABLE IF NOT EXISTS mokivo_automation_approvals (id " + pk + " PRIMARY KEY, action TEXT NOT NULL, title TEXT NOT NULL, detail TEXT NOT NULL, status TEXT DEFAULT 'pending', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    db("INSERT INTO mokivo_automation_settings(name,value) VALUES(?,?) ON CONFLICT(name) DO NOTHING", ("enabled", "1"))
    db("CREATE TABLE IF NOT EXISTS mokivo_reel_patterns (media_id TEXT PRIMARY KEY, source TEXT NOT NULL, account TEXT, caption TEXT, hook_line TEXT, hook_type TEXT, cta TEXT, hashtags TEXT, metrics TEXT, observed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")

    def caption_signals(caption):
        raw = str(caption or "").strip()
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        hook = (lines[0] if lines else raw)[:220]
        low = hook.lower()
        if "?" in hook or re.search(r"\b(why|what|how|क्या|क्यों|कैसे|कौन)\b", low):
            hook_type = "question"
        elif re.match(r"^(\d+|top \d+|[0-9]+ ways)", low):
            hook_type = "numbered-list"
        elif re.search(r"\b(secret|truth|nobody|wait|देखो|सुनो|सच|राज़|पता)\b", low):
            hook_type = "curiosity"
        elif re.search(r"\b(stop|mistake|problem|गलती|समस्या|मत करो|बंद)\b", low):
            hook_type = "problem-warning"
        elif re.search(r"\b(when|once|story|एक दिन|जब|मेरे साथ)\b", low):
            hook_type = "story"
        else:
            hook_type = "statement" if hook else "unknown"
        full = raw.lower()
        cta = next((name for name, pattern in [
            ("comment", r"\b(comment|नीचे लिख|कमेंट)\b"),
            ("direct-message", r"\b(dm me|message me|inbox|dm करो|मैसेज)\b"),
            ("follow", r"\b(follow|फॉलो)\b"),
            ("save", r"\b(save this|save it|सेव)\b"),
            ("share", r"\b(share|शेयर)\b"),
        ] if re.search(pattern, full)), "none-detected")
        hashtags = re.findall(r"#[\w]+", raw, flags=re.UNICODE)[:12]
        return {"hook_line": hook, "hook_type": hook_type, "cta": cta, "hashtags": hashtags}

    def store_pattern(media_id, source, account, caption, metrics):
        if not media_id:
            return
        signals = caption_signals(caption)
        db("INSERT INTO mokivo_reel_patterns(media_id,source,account,caption,hook_line,hook_type,cta,hashtags,metrics,observed_at) VALUES(?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(media_id) DO UPDATE SET source=excluded.source,account=excluded.account,caption=excluded.caption,hook_line=excluded.hook_line,hook_type=excluded.hook_type,cta=excluded.cta,hashtags=excluded.hashtags,metrics=excluded.metrics,observed_at=CURRENT_TIMESTAMP",
           (str(media_id), source, str(account or "")[:100], str(caption or "")[:2000], signals["hook_line"], signals["hook_type"], signals["cta"], json.dumps(signals["hashtags"], ensure_ascii=False), json.dumps(metrics or {}, ensure_ascii=False)))

    def get_setting(name, default=""):
        rows, _ = db("SELECT value FROM mokivo_automation_settings WHERE name=?", (name,), True)
        return rows[0][0] if rows else default

    def token():
        rows, _ = db("SELECT value FROM settings WHERE name=?", ("instagram_access_token",), True)
        return (rows[0][0] if rows and rows[0][0] else os.getenv("ACCESS_TOKEN") or os.getenv("TOKEN") or "").strip()

    async def graph(client, path, params=None):
        tok = token()
        if not tok:
            raise RuntimeError("Instagram is not connected. Reconnect Instagram in Mokivo.")
        r = await client.get(f"{GRAPH}/{path.lstrip('/')}", headers={"Authorization": f"Bearer {tok}"}, params=params or {})
        try: body = r.json()
        except Exception: body = {}
        if r.status_code >= 400:
            msg = body.get("error", {}).get("message", "Instagram API request failed")
            raise RuntimeError(str(msg)[:350])
        return body

    async def run_cycle():
        started = time.time()
        notes, health = [], []
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                acct = await graph(client, "me/assigned_instagram_accounts", {"fields":"id,username"})
                accounts = acct.get("data", [])
                if not accounts:
                    raise RuntimeError("No Instagram professional account is connected.")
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
                    raise RuntimeError("The selected Instagram account is not available with this Meta connection. Reconnect that account.")
                account_id = str(account["id"])
                media = await graph(client, f"{account_id}/media", {"fields":"id,caption,media_type,media_product_type,permalink,timestamp", "limit":"50"})
                reels = [x for x in media.get("data",[]) if x.get("media_product_type") == "REELS" or x.get("media_type") == "VIDEO"]
                saved = 0
                for item in reels[:25]:
                    metrics = {}
                    try:
                        ins = await graph(client, f"{item['id']}/insights", {"metric":"views,reach,likes,comments,shares,saved,total_interactions"})
                        for m in ins.get("data",[]):
                            vals=m.get("values") or []
                            value=vals[0].get("value") if vals else m.get("value")
                            if value is not None: metrics[m.get("name","")]=value
                    except Exception as exc:
                        metrics["_insight_note"] = str(exc)[:180]
                    try:
                        store_pattern(item.get("id"), "own", account.get("username", ""), item.get("caption", ""), metrics)
                        db("INSERT INTO ai_reel_memory(media_id,account_id,caption,media_type,permalink,published_at,metrics,synced_at) VALUES(?,?,?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(media_id) DO UPDATE SET account_id=excluded.account_id,caption=excluded.caption,media_type=excluded.media_type,permalink=excluded.permalink,published_at=excluded.published_at,metrics=excluded.metrics,synced_at=CURRENT_TIMESTAMP", (str(item.get("id")),account_id,item.get("caption", ""),item.get("media_product_type") or item.get("media_type", ""),item.get("permalink", ""),item.get("timestamp", ""),json.dumps(metrics)))
                        saved += 1
                    except Exception as exc:
                        notes.append("Reel memory save issue: "+str(exc)[:160])
                health.append(f"Connected account: @{account.get('username','unknown')}")
                health.append(f"Recent media checked: {len(media.get('data',[]))}; Reels/video metrics synced: {saved}")
                # Competitor profiles are a background signal only; never display their post feed here.
                try:
                    comp_rows, _ = db("SELECT username FROM mokivo_competitors ORDER BY username", fetch=True)
                    comp_ok, comp_fail = 0, 0
                    for (handle,) in comp_rows[:10]:
                        try:
                            fields=f"business_discovery.username({handle}){{username,followers_count,media_count,media.limit(12){{id,caption,media_product_type,media_type,timestamp,like_count,comments_count}}}}"
                            data=await graph(client, account_id, {"fields":fields})
                            profile=data.get("business_discovery") or {}
                            posts=[]
                            for p in (profile.get("media") or {}).get("data",[]):
                                posts.append({"id":p.get("id"),"caption":p.get("caption", ""),"type":p.get("media_product_type") or p.get("media_type", ""),"timestamp":p.get("timestamp", ""),"likes":p.get("like_count",0),"comments":p.get("comments_count",0)})
                                if str(p.get("media_product_type") or p.get("media_type") or "").upper() in ("REELS", "VIDEO"):
                                    store_pattern(p.get("id"), "competitor", handle, p.get("caption", ""), {"likes":p.get("like_count",0),"comments":p.get("comments_count",0)})
                            db("UPDATE mokivo_competitors SET name=?,followers=?,media_count=?,posts_json=?,error=NULL,synced_at=CURRENT_TIMESTAMP WHERE username=?",(profile.get("name") or "",int(profile.get("followers_count") or 0),int(profile.get("media_count") or 0),json.dumps(posts),handle))
                            comp_ok+=1
                        except Exception as exc:
                            db("UPDATE mokivo_competitors SET error=? WHERE username=?",(str(exc)[:350],handle));comp_fail+=1
                    if comp_rows: health.append(f"Competitor signals refreshed: {comp_ok} ok, {comp_fail} need attention")
                except Exception as exc:
                    notes.append("Competitor sync unavailable: "+str(exc)[:160])
            # The AI can analyze and recommend; it cannot issue arbitrary account mutations.
            decision = await make_decision(account.get("username", ""))
            if decision:
                for item in decision[:5]:
                    if not isinstance(item,dict): continue
                    title=str(item.get("title","Account improvement"))[:180]
                    detail=str(item.get("detail",""))[:900]
                    priority=str(item.get("priority","normal"))[:20]
                    db("INSERT INTO mokivo_automation_decisions(title,detail,priority) VALUES(?,?,?)",(title,detail,priority))
            summary = f"Checked @{account.get('username','unknown')}; synced {saved} Reel/video records; generated {len(decision) if decision else 0} recommendations."
            if notes: summary += " Notes: " + " | ".join(notes[:3])
            db("INSERT INTO mokivo_automation_runs(status,summary,detail) VALUES(?,?,?)",("success",summary,"\n".join(health+notes)))
            return {"ok":True,"message":summary,"duration_seconds":round(time.time()-started,1)}
        except Exception as exc:
            message=str(exc)[:500]
            db("INSERT INTO mokivo_automation_runs(status,summary,detail) VALUES(?,?,?)",("error","Automation check failed",message))
            raise

    async def make_decision(username):
        # Build compact evidence from actual synced metrics and competitor observations.
        own, _ = db("SELECT caption,metrics,published_at FROM ai_reel_memory ORDER BY published_at DESC LIMIT 30", fetch=True)
        competitors, _ = db("SELECT username,followers,posts_json FROM mokivo_competitors ORDER BY followers DESC", fetch=True)
        own_data=[]
        for row in own:
            try: m=json.loads(row[1] or "{}")
            except Exception: m={}
            own_data.append({"caption":(row[0] or "")[:150],"views":m.get("views",m.get("plays",0)),"reach":m.get("reach",0),"likes":m.get("likes",0),"comments":m.get("comments",0),"shares":m.get("shares",0),"saves":m.get("saved",m.get("saves",0))})
        comp_data=[]
        for row in competitors:
            try: posts=json.loads(row[2] or "[]")
            except Exception: posts=[]
            comp_data.append({"username":row[0],"followers":row[1],"recent_public_posts":[{"caption":(p.get("caption") or "")[:120],"likes":p.get("likes",0),"comments":p.get("comments",0),"type":p.get("type","")} for p in posts if str(p.get("type","")).upper()=="REELS"][:6]})
        prompt=("You are Mokivo, an Instagram operations analyst. Analyze this account's real available data. Return ONLY a JSON array of up to 5 actionable recommendations, each with title, detail, priority (high/normal/low). Focus on account health, content performance, audience response and next operational improvements. Do not invent metrics. Do not recommend fake engagement, mass-following, scraping, or policy violations. Do not claim you changed settings or published anything. Competitor data is public and does not include their reach or saves. If evidence is insufficient, say what data is missing.\n"+json.dumps({"account":username,"own_recent_reels":own_data,"public_competitor_signals":comp_data},ensure_ascii=False)[:10000])
        providers=[]
        if os.getenv("GEMINI_API_KEY"): providers.append("gemini")
        if os.getenv("OPENROUTER_API_KEY"): providers.append("openrouter")
        if os.getenv("ANTHROPIC_API_KEY"): providers.append("claude")
        for provider in providers:
            try:
                async with httpx.AsyncClient(timeout=45) as c:
                    if provider=="gemini":
                        model=os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite")
                        r=await c.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",headers={"x-goog-api-key":os.getenv("GEMINI_API_KEY")},json={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.2,"maxOutputTokens":1500}})
                        b=r.json(); r.raise_for_status(); raw="\n".join(x.get("text","") for x in b.get("candidates",[{}])[0].get("content",{}).get("parts",[]))
                    elif provider=="openrouter":
                        r=await c.post("https://openrouter.ai/api/v1/chat/completions",headers={"Authorization":"Bearer "+os.getenv("OPENROUTER_API_KEY"),"Content-Type":"application/json"},json={"model":os.getenv("OPENROUTER_MODEL","openrouter/free"),"messages":[{"role":"user","content":prompt}],"temperature":0.2,"max_tokens":1500})
                        b=r.json(); r.raise_for_status(); raw=b.get("choices",[{}])[0].get("message",{}).get("content","")
                    else:
                        r=await c.post("https://api.anthropic.com/v1/messages",headers={"x-api-key":os.getenv("ANTHROPIC_API_KEY"),"anthropic-version":"2023-06-01","content-type":"application/json"},json={"model":os.getenv("CLAUDE_MODEL","claude-sonnet-4-5-20250929"),"max_tokens":1500,"temperature":0.2,"messages":[{"role":"user","content":prompt}]})
                        b=r.json(); r.raise_for_status(); raw="\n".join(x.get("text","") for x in b.get("content",[]) if x.get("type")=="text")
                raw=raw.strip().removeprefix("```json").removesuffix("```").strip()
                parsed=json.loads(raw)
                return parsed if isinstance(parsed,list) else []
            except Exception:
                continue
        return []

    @router.get("/automation", response_class=HTMLResponse)
    def page(_=Depends(require_admin)):
        return HTMLResponse(PAGE)

    @router.get("/api/automation/status")
    def status(_=Depends(require_admin)):
        runs,_=db("SELECT status,summary,detail,created_at FROM mokivo_automation_runs ORDER BY id DESC LIMIT 8",fetch=True)
        decisions,_=db("SELECT title,detail,priority,created_at FROM mokivo_automation_decisions ORDER BY id DESC LIMIT 8",fetch=True)
        approvals,_=db("SELECT action,title,detail,status,created_at FROM mokivo_automation_approvals WHERE status='pending' ORDER BY id DESC LIMIT 8",fetch=True)
        def rows(items, fields): return [dict(zip(fields,[str(v or "") for v in row])) for row in items]
        latest=runs[0] if runs else None
        return {"enabled":get_setting("enabled","1")=="1","health":(latest[2] or latest[1]) if latest else "No background check has run yet.","runs":rows(runs,["status","title","detail","created_at"]),"decisions":rows(decisions,["title","detail","priority","created_at"]),"approvals":rows(approvals,["action","title","detail","status","created_at"])}

    @router.post("/api/automation/settings")
    async def settings(request: Request,_=Depends(require_admin)):
        body=await request.json(); enabled=body.get("enabled")
        if not isinstance(enabled,bool): raise HTTPException(400,"enabled must be true or false")
        db("INSERT INTO mokivo_automation_settings(name,value) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",("enabled","1" if enabled else "0"))
        return {"ok":True,"enabled":enabled}

    @router.post("/api/automation/run")
    async def run_now(_=Depends(require_admin)):
        try: return await run_cycle()
        except Exception as exc: raise HTTPException(502,str(exc)[:500])

    app.include_router(router)
    app.state.mokivo_automation_cycle=run_cycle
    app.state.mokivo_automation_enabled=lambda: get_setting("enabled","1")=="1"
