# Mokivo AI Studio: strategy memory + Instagram Reel performance learning.
import os, re, json
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

GRAPH_API = "https://graph.facebook.com/v26.0"

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mokivo AI Studio</title>
<style>
:root{color-scheme:dark;--bg:#090609;--panel:#170d12;--line:#48202b;--muted:#bca9af;--text:#fff1f4;--accent:#e33456;--cyan:#ff8198;--green:#ff91a4}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 10% 0%,#35101d 0,transparent 40%),var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}.wrap{max-width:1050px;margin:auto;padding:26px 16px 60px}.top{display:flex;justify-content:space-between;gap:12px;margin-bottom:24px}.brand{font-weight:800}.brand span{color:var(--cyan)}.pill{border:1px solid var(--line);border-radius:99px;padding:6px 10px;color:var(--muted);font-size:12px}h1{font-size:clamp(30px,6vw,48px);line-height:1.06;margin:0 0 10px;letter-spacing:-1.5px}.sub{color:var(--muted);max-width:720px;margin:0 0 25px}.layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:16px}.panel{background:linear-gradient(145deg,rgba(24,31,49,.96),rgba(14,18,30,.97));border:1px solid var(--line);border-radius:18px;padding:18px;box-shadow:0 14px 40px #0003;margin-bottom:15px}.panel h2{font-size:17px;margin:0 0 15px}.field{margin:0 0 13px}label{display:block;font-size:12px;color:var(--muted);margin-bottom:6px}input,select,textarea{width:100%;background:#10090d;color:var(--text);border:1px solid #48202b;border-radius:10px;padding:11px 12px;font:inherit;outline:none}input:focus,select:focus,textarea:focus{border-color:var(--accent)}textarea{min-height:230px;resize:vertical}.row{display:grid;grid-template-columns:1fr 1fr;gap:10px}.btn{border:0;border-radius:10px;padding:11px 15px;font-weight:750;background:linear-gradient(100deg,var(--accent),var(--cyan));color:#0b0d17;cursor:pointer}.btn:disabled{opacity:.5;cursor:wait}.btn.alt{background:#241018;color:var(--text);border:1px solid #552638}.actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:12px}.status{font-size:12px;color:var(--muted);min-height:20px;margin-top:9px}.draft{padding:10px;border:1px solid var(--line);border-radius:10px;margin-top:8px;display:flex;justify-content:space-between;gap:10px;align-items:center}.draft button{background:#241018;border:1px solid #552638;color:var(--text);border-radius:8px;padding:7px 10px}.small{font-size:12px;color:var(--muted)}.metricgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:9px}.metric{background:#120a0e;border:1px solid var(--line);border-radius:12px;padding:12px}.metric b{display:block;font-size:21px;color:var(--cyan)}.metric span{font-size:11px;color:var(--muted)}.reel{padding:12px 0;border-top:1px solid var(--line)}.reelhead{display:flex;justify-content:space-between;gap:10px}.tag{font-size:10px;color:var(--green)}.error{color:#ff9b9b;font-size:12px;margin-top:7px;overflow-wrap:anywhere}@media(max-width:760px){.layout{grid-template-columns:1fr}.wrap{padding-top:18px}.metricgrid{grid-template-columns:repeat(2,1fr)}}
</style></head><body><main class="wrap">
<div class="top"><div class="brand">MOKIVO <span>SPACE</span> / AI STUDIO</div><div class="pill">SEMI-AUTONOMOUS · HUMAN APPROVAL</div></div>
<h1>Make content.<br><span style="color:var(--cyan)">Learn what works.</span></h1><p class="sub">Mokivo remembers your strategy and saved scripts, syncs available Instagram Reel insights, and uses past performance to improve future content.</p>
<section class="panel"><h2>00 / Strategy Brain</h2><p class="small">Your permanent brand instructions. Mokivo reads this before generating content.</p><textarea id="strategy" style="min-height:130px" maxlength="8000" placeholder="Describe your brand, audience, style, goals and what to avoid…"></textarea><div class="actions"><button class="btn" id="saveStrategy">Save strategy</button></div><div class="status" id="strategyStatus"></div></section>
<div class="layout"><section class="panel"><h2>01 / Create content</h2><div class="field"><label for="topic">Topic or product</label><input id="topic" maxlength="500" placeholder="e.g. Why small businesses need Instagram"></div>
<div class="row"><div class="field"><label for="kind">Content type</label><select id="kind"><option>Reel script + hook</option><option>Caption + hashtags</option><option>Content ideas</option><option>Carousel outline</option><option>Story sequence</option><option>Full content pack</option></select></div><div class="field"><label for="language">Language</label><select id="language"><option>Natural Hindi</option><option>Hinglish</option><option>English</option></select></div></div>
<div class="row"><div class="field"><label for="audience">Target audience</label><input id="audience" maxlength="180" value="Indian Instagram audience"></div><div class="field"><label for="tone">Tone</label><select id="tone"><option>Engaging and natural</option><option>Funny and relatable</option><option>Professional and trustworthy</option><option>Emotional storytelling</option><option>Bold and direct</option></select></div></div><div class="field"><label for="goal">Goal (optional)</label><input id="goal" maxlength="180" placeholder="e.g. comments, leads, profile visits"></div><button class="btn" id="generate">Generate with Mokivo AI ↗</button><div class="status" id="status"></div></section>
<section class="panel"><h2>02 / Review your draft</h2><textarea id="output" placeholder="Your generated content will appear here. Edit before saving." spellcheck="true"></textarea><div class="actions"><button class="btn" id="save">Save script / draft</button><button class="btn alt" id="copy">Copy text</button><button class="btn alt" id="clear">Clear</button></div><div class="status" id="saveStatus"></div><div style="margin-top:16px"><h2>Saved scripts & drafts</h2><div id="draftList" class="small">Loading…</div></div></section></div>
<section class="panel"><div class="reelhead"><div><h2>03 / Reel Performance Memory</h2><p class="small">Syncs recent Reels and available insights when this page opens, when you tap Sync, and before AI generation.</p></div><button class="btn" id="sync">Sync Instagram</button></div><div class="status" id="syncStatus"></div><div class="metricgrid" id="summary"><div class="metric"><b>—</b><span>Reels tracked</span></div><div class="metric"><b>—</b><span>Total views</span></div><div class="metric"><b>—</b><span>Total shares</span></div><div class="metric"><b>—</b><span>Total saves</span></div></div><div id="reelList" class="small" style="margin-top:14px">Waiting for first sync…</div></section>
<p class="small">Instagram only returns metrics allowed for your account, media type and API permissions. Watch-time/retention metrics may not be available for every Reel. Older Reels without a saved script are still analyzed using their captions and metrics.</p></main>
<script>
const $=id=>document.getElementById(id);let busy=false;async function api(path,options={}){const r=await fetch(path,{...options,headers:{'Content-Type':'application/json',...(options.headers||{})}});let d={};try{d=await r.json()}catch{}if(!r.ok)throw new Error(d.detail||'Request failed ('+r.status+')');return d}
$('saveStrategy').onclick=async()=>{try{await api('/api/ai/strategy',{method:'POST',body:JSON.stringify({strategy:$('strategy').value})});$('strategyStatus').textContent='Strategy saved. Future generations will use it.'}catch(e){$('strategyStatus').textContent=e.message}};
async function loadStrategy(){try{const d=await api('/api/ai/strategy');$('strategy').value=d.strategy||''}catch(e){$('strategyStatus').textContent=e.message}}
$('generate').onclick=async()=>{if(busy)return;const topic=$('topic').value.trim();if(!topic){$('status').textContent='Enter a topic first.';return}busy=true;$('generate').disabled=true;$('status').textContent='Syncing performance memory, then creating…';try{try{await api('/api/ai/sync-performance',{method:'POST',body:'{}'})}catch(e){}const d=await api('/api/ai/generate',{method:'POST',body:JSON.stringify({topic,kind:$('kind').value,language:$('language').value,audience:$('audience').value,tone:$('tone').value,goal:$('goal').value})});$('output').value=d.text||'';$('status').textContent='Generated using '+(d.provider||'AI')+'. Learned from '+(d.learning_reels||0)+' tracked Reels.';loadReels()}catch(e){$('status').textContent=e.message}finally{busy=false;$('generate').disabled=false}};
$('save').onclick=async()=>{const content=$('output').value.trim();if(!content){$('saveStatus').textContent='Nothing to save yet.';return}try{await api('/api/ai/drafts',{method:'POST',body:JSON.stringify({title:$('topic').value.trim().slice(0,120)||'Untitled script',content,kind:$('kind').value})});$('saveStatus').textContent='Saved. Mokivo will try to match this script to a published Reel.';loadDrafts()}catch(e){$('saveStatus').textContent=e.message}};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('output').value);$('saveStatus').textContent='Copied.'}catch(e){$('saveStatus').textContent='Select the text and copy it manually.'}};$('clear').onclick=()=>{$('output').value='';$('saveStatus').textContent=''};
async function loadDrafts(){try{const d=await api('/api/ai/drafts');const root=$('draftList');root.replaceChildren();if(!d.drafts.length){root.textContent='No saved scripts yet.';return}d.drafts.forEach(x=>{const row=document.createElement('div');row.className='draft';const title=document.createElement('span');title.textContent=x.title+' · '+x.created_at;const b=document.createElement('button');b.textContent='Open';b.onclick=()=>{$('output').value=x.content;window.scrollTo({top:document.body.scrollHeight,behavior:'smooth'})};row.append(title,b);root.append(row)})}catch(e){$('draftList').textContent=e.message}}
function fmt(v){return Number(v||0).toLocaleString('en-IN')}
async function loadReels(){try{const d=await api('/api/ai/reels');$('summary').innerHTML='';[['Reels tracked',d.summary.reels],['Total views',d.summary.views],['Total shares',d.summary.shares],['Total saves',d.summary.saves]].forEach(([k,v])=>{const x=document.createElement('div');x.className='metric';const b=document.createElement('b');b.textContent=fmt(v);const s=document.createElement('span');s.textContent=k;x.append(b,s);$('summary').append(x)});const root=$('reelList');root.replaceChildren();if(!d.reels.length){root.textContent='No Reels found yet. Check Instagram connection and permissions.';return}d.reels.forEach(x=>{const row=document.createElement('div');row.className='reel';const h=document.createElement('div');h.className='reelhead';const title=document.createElement('b');title.textContent=(x.caption||'Instagram Reel').slice(0,100);const tag=document.createElement('span');tag.className='tag';tag.textContent=x.script_match?'SCRIPT MATCHED':'CAPTION ANALYSIS';h.append(title,tag);const stats=document.createElement('div');stats.className='small';stats.textContent='Views '+fmt(x.views)+' · Reach '+fmt(x.reach)+' · Likes '+fmt(x.likes)+' · Comments '+fmt(x.comments)+' · Shares '+fmt(x.shares)+' · Saves '+fmt(x.saves);const note=document.createElement('div');note.className='small';note.textContent=x.analysis;row.append(h,stats,note);if(x.insight_errors&&Object.keys(x.insight_errors).length){const err=document.createElement('div');err.className='error';err.textContent='Instagram metric errors: '+Object.entries(x.insight_errors).map(([k,v])=>k+': '+v).join(' | ');row.append(err)}root.append(row)})}catch(e){$('reelList').textContent=e.message}}
$('sync').onclick=async()=>{const b=$('sync');b.disabled=true;$('syncStatus').textContent='Fetching recent Reels and insights…';try{const d=await api('/api/ai/sync-performance',{method:'POST',body:'{}'});$('syncStatus').textContent='Synced '+d.synced+' Reels. '+d.message;await loadReels()}catch(e){$('syncStatus').textContent=e.message}finally{b.disabled=false}};
loadStrategy();loadDrafts();loadReels();$('sync').click();
</script></body></html>"""


def install_ai_studio(app, db, require_admin):
    router = APIRouter()
    pg = bool(os.getenv("DATABASE_URL", "").strip())
    pk = "SERIAL" if pg else "INTEGER"
    db("CREATE TABLE IF NOT EXISTS ai_drafts (id " + pk + " PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    db("CREATE TABLE IF NOT EXISTS ai_strategy (id INTEGER PRIMARY KEY, strategy TEXT NOT NULL, updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    db("CREATE TABLE IF NOT EXISTS ai_reel_scripts (id " + pk + " PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL, kind TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    db("CREATE TABLE IF NOT EXISTS ai_reel_memory (media_id TEXT PRIMARY KEY, account_id TEXT, caption TEXT, media_type TEXT, permalink TEXT, published_at TEXT, script_id INTEGER, metrics TEXT NOT NULL DEFAULT '{}', synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    db("CREATE TABLE IF NOT EXISTS ai_reel_snapshots (id " + pk + " PRIMARY KEY, media_id TEXT NOT NULL, metrics TEXT NOT NULL, captured_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")

    def strategy_text():
        rows, _ = db("SELECT strategy FROM ai_strategy WHERE id=1", fetch=True)
        return rows[0][0] if rows else ""

    def normalize(value):
        return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (value or "").lower())).strip()

    def match_saved_script(caption):
        cap = normalize(caption)
        if not cap: return None
        rows, _ = db("SELECT id,title,content FROM ai_reel_scripts ORDER BY id DESC LIMIT 200", fetch=True)
        best = None
        for sid, title, content in rows:
            full = normalize(content)
            if cap in full: return int(sid)
            words, script_words = set(cap.split()), set(full.split())
            if len(words) >= 5:
                score = len(words & script_words) / max(1, len(words))
                if score >= 0.82 and (best is None or score > best[0]): best = (score, int(sid))
        return best[1] if best else None

    def access_token():
        return (os.getenv("TOKEN") or os.getenv("ACCESS_TOKEN") or "").strip()

    async def graph_get(client, path, params=None):
        tok = access_token()
        if not tok: raise HTTPException(503, "Instagram access token is missing. Check the existing Render TOKEN / ACCESS_TOKEN environment variable.")
        res = await client.get(f"{GRAPH_API}/{path.lstrip('/')}", headers={"Authorization": f"Bearer {tok}"}, params=params or {})
        if res.status_code >= 400:
            try: msg = res.json().get("error", {}).get("message", "Instagram API request failed.")
            except Exception: msg = "Instagram API request failed."
            raise HTTPException(502, str(msg)[:500])
        return res.json()

    async def get_account_media(client):
        data = await graph_get(client, "me/assigned_instagram_accounts", {"fields": "id,username"})
        accounts = data.get("data", [])
        if not accounts: raise HTTPException(404, "No assigned Instagram account found. Check the existing Instagram connection.")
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
        media = await graph_get(client, f"{account['id']}/media", {"fields": "id,caption,media_type,media_product_type,permalink,timestamp", "limit": "50"})
        return account, media.get("data", [])

    async def get_insights(client, media_id):
        result, errors = {}, {}
        for metric in ("views", "reach", "likes", "comments", "shares", "saved", "total_interactions", "plays", "ig_reels_avg_watch_time", "ig_reels_video_view_total_time"):
            try:
                data = await graph_get(client, f"{media_id}/insights", {"metric": metric})
                for item in data.get("data", []):
                    values = item.get("values") or []
                    value = values[0].get("value") if values else item.get("value")
                    if value is not None: result[item.get("name", metric)] = value
                    else: errors[metric] = "Meta returned no value."
            except HTTPException as exc:
                errors[metric] = str(exc.detail)[:300]
        result["_insight_errors"] = errors
        return result

    def val(metrics, *keys):
        for key in keys:
            x = metrics.get(key)
            if isinstance(x, (int, float)): return x
        return 0

    def learning_context():
        rows, _ = db("SELECT media_id,caption,media_type,published_at,script_id,metrics FROM ai_reel_memory ORDER BY published_at DESC LIMIT 50", fetch=True)
        items = []
        for r in rows:
            try: m = json.loads(r[5] or "{}")
            except Exception: m = {}
            items.append({"views": val(m, "views", "plays"), "reach": val(m, "reach"), "likes": val(m, "likes"), "comments": val(m, "comments"), "shares": val(m, "shares"), "saves": val(m, "saved", "saves"), "script": bool(r[4]), "caption": (r[1] or "")[:180]})
        top = sorted(items, key=lambda x: x["views"], reverse=True)[:10]
        lines = ["Instagram Reel performance (only metrics actually returned by Meta):"]
        for x in top:
            lines.append(f"- views {x['views']}; reach {x['reach']}; likes {x['likes']}; comments {x['comments']}; shares {x['shares']}; saves {x['saves']}; saved-script-match={x['script']}; caption={x['caption']}")
        matches = sum(1 for x in items if x["script"])
        lines.append(f"Saved script matched for {matches}/{len(items)} Reels. Unmatched Reels are caption/metric examples, not confirmed full spoken scripts.")
        try:
            patterns, _ = db("SELECT source,account,hook_line,hook_type,cta,metrics FROM mokivo_reel_patterns ORDER BY observed_at DESC LIMIT 80", fetch=True)
            own_patterns, competitor_patterns = [], []
            for p in patterns:
                try: m = json.loads(p[5] or "{}")
                except Exception: m = {}
                entry = {"account":p[1] or "", "hook":(p[2] or "")[:180], "type":p[3] or "unknown", "cta":p[4] or "none-detected", "views":val(m,"views","plays"), "likes":val(m,"likes"), "comments":val(m,"comments"), "shares":val(m,"shares"), "saves":val(m,"saved","saves")}
                (own_patterns if p[0] == "own" else competitor_patterns).append(entry)
            own_patterns.sort(key=lambda x:x["views"], reverse=True)
            lines.append("Caption-derived hook and CTA signals (not spoken-audio transcripts):")
            for x in own_patterns[:10]:
                lines.append(f"- OWN: hook-type={x['type']}; CTA={x['cta']}; views={x['views']}; shares={x['shares']}; saves={x['saves']}; opening={x['hook']}")
            for x in competitor_patterns[:12]:
                lines.append(f"- PUBLIC COMPETITOR @{x['account']}: hook-type={x['type']}; CTA={x['cta']}; likes={x['likes']}; comments={x['comments']}; opening={x['hook']}")
            if not patterns:
                lines.append("No caption pattern records yet; the next scheduled background learning run will populate them.")
        except Exception:
            lines.append("Caption pattern analysis will be available after the next background sync.")
        lines.append("Look for repeatable patterns, but do not claim causation from small samples. Prioritize reach-relative engagement, shares and saves over views alone. Never pretend caption text reveals the spoken hook.")
        return "\n".join(lines)[:11000]

    @router.get("/ai-studio", response_class=HTMLResponse)
    def page(_=Depends(require_admin)):
        return HTMLResponse(PAGE)

    @router.get("/api/ai/strategy")
    def read_strategy(_=Depends(require_admin)):
        return {"strategy": strategy_text()}

    @router.post("/api/ai/strategy")
    async def save_strategy(request: Request, _=Depends(require_admin)):
        try: data = await request.json()
        except Exception: raise HTTPException(400, "Invalid JSON.")
        value = str(data.get("strategy", "")).strip()[:8000]
        db("INSERT INTO ai_strategy(id,strategy) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET strategy=excluded.strategy,updated_at=CURRENT_TIMESTAMP", (value,))
        return {"ok": True}

    @router.post("/api/ai/sync-performance")
    async def sync_performance(_=Depends(require_admin)):
        synced = 0
        try:
            async with httpx.AsyncClient(timeout=25) as client:
                account, media_items = await get_account_media(client)
                for item in media_items:
                    media_id = str(item.get("id", "")).strip()
                    media_type = str(item.get("media_product_type") or item.get("media_type") or "").upper()
                    if not media_id or media_type not in ("REELS", "VIDEO", "IG_REELS"): continue
                    metrics = await get_insights(client, media_id)
                    script_id = match_saved_script(item.get("caption", ""))
                    db("INSERT INTO ai_reel_memory(media_id,account_id,caption,media_type,permalink,published_at,script_id,metrics,synced_at) VALUES(?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(media_id) DO UPDATE SET account_id=excluded.account_id,caption=excluded.caption,media_type=excluded.media_type,permalink=excluded.permalink,published_at=excluded.published_at,script_id=COALESCE(excluded.script_id,ai_reel_memory.script_id),metrics=excluded.metrics,synced_at=CURRENT_TIMESTAMP", (media_id, str(account.get("id")), item.get("caption", ""), media_type, item.get("permalink", ""), item.get("timestamp", ""), script_id, json.dumps(metrics)))
                    db("INSERT INTO ai_reel_snapshots(media_id,metrics) VALUES(?,?)", (media_id, json.dumps(metrics)))
                    synced += 1
            diagnostic_rows, _ = db("SELECT metrics FROM ai_reel_memory ORDER BY published_at DESC LIMIT 50", fetch=True)
            failures = {}
            for row in diagnostic_rows:
                try:
                    saved_metrics = json.loads(row[0] or "{}")
                    for metric, reason in (saved_metrics.get("_insight_errors") or {}).items():
                        failures.setdefault(metric, reason)
                except Exception: pass
            if failures:
                details = " | ".join(f"{name}: {reason}" for name, reason in list(failures.items())[:5])
                message = f"Account @{account.get('username','')} · synced {synced} Reels. Meta rejected some insight metrics: {details}"
            else:
                message = f"Account @{account.get('username','')} · synced {synced} Reels. No metric errors were reported."
            return {"ok": True, "synced": synced, "message": message, "metric_errors": failures}
        except HTTPException: raise
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise HTTPException(502, f"Instagram sync failed: {type(exc).__name__}. Check token permissions and try again.")

    @router.get("/api/ai/reels")
    def list_reels(_=Depends(require_admin)):
        rows, _ = db("SELECT media_id,caption,media_type,permalink,published_at,script_id,metrics FROM ai_reel_memory ORDER BY published_at DESC LIMIT 50", fetch=True)
        reels, summary = [], {"reels": len(rows), "views": 0, "shares": 0, "saves": 0}
        for r in rows:
            try: m = json.loads(r[6] or "{}")
            except Exception: m = {}
            item = {"media_id": r[0], "caption": r[1] or "", "media_type": r[2], "permalink": r[3], "published_at": r[4], "script_match": bool(r[5]), "views": val(m, "views", "plays"), "reach": val(m, "reach"), "likes": val(m, "likes"), "comments": val(m, "comments"), "shares": val(m, "shares"), "saves": val(m, "saved", "saves"), "analysis": "Saved script linked." if r[5] else "No saved script match; learning from caption and returned metrics.", "insight_errors": m.get("_insight_errors", {})}
            summary["views"] += item["views"]; summary["shares"] += item["shares"]; summary["saves"] += item["saves"]
            reels.append(item)
        return {"reels": reels, "summary": summary}

    @router.post("/api/ai/generate")
    async def generate(request: Request, _=Depends(require_admin)):
        gemini_key, openrouter_key = os.getenv("GEMINI_API_KEY", "").strip(), os.getenv("OPENROUTER_API_KEY", "").strip()
        if not gemini_key and not openrouter_key: raise HTTPException(503, "Add GEMINI_API_KEY or OPENROUTER_API_KEY in Render environment.")
        try: data = await request.json()
        except Exception: raise HTTPException(400, "Invalid JSON request.")
        topic = str(data.get("topic", "")).strip()[:500]
        if not topic: raise HTTPException(400, "Please enter a topic.")
        kind, language = str(data.get("kind", "Reel script + hook"))[:80], str(data.get("language", "Natural Hindi"))[:40]
        audience, tone, goal = str(data.get("audience", "Indian Instagram audience"))[:180], str(data.get("tone", "Engaging and natural"))[:80], str(data.get("goal", ""))[:180]
        learning_count = db("SELECT COUNT(*) FROM ai_reel_memory", fetch=True)[0][0][0]
        prompt = ("You are Mokivo AI, a practical Instagram content strategist. Create specific original content. For Reels include a first-2-second hook, spoken script, visual/action suggestions, CTA and duration. Use the owner's saved strategy and the actual performance evidence. Do not infer causation from small samples, invent metrics or make fake guarantees. If data is limited, say so and suggest tests. Return plain text.\n\n"
                  f"OWNER STRATEGY:\n{strategy_text() or 'No owner strategy saved.'}\n\nINSTAGRAM PERFORMANCE MEMORY:\n{learning_context()}\n\nTopic: {topic}\nContent type: {kind}\nLanguage: {language}\nAudience: {audience}\nTone: {tone}\nGoal: {goal or 'Not specified'}")
        if gemini_key:
            model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            try:
                async with httpx.AsyncClient(timeout=14) as client:
                    res = await client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", headers={"x-goog-api-key": gemini_key}, json={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"temperature":0.75,"maxOutputTokens":2200}})
                if res.status_code < 400:
                    parts = res.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    answer = "\n".join(x.get("text", "") for x in parts if x.get("text")).strip()
                    if answer: return JSONResponse({"text":answer,"provider":"Gemini","model":model,"learning_reels":learning_count})
            except (httpx.HTTPError, ValueError, KeyError, IndexError): pass
        if openrouter_key:
            model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
            try:
                async with httpx.AsyncClient(timeout=35) as client:
                    res = await client.post("https://openrouter.ai/api/v1/chat/completions", headers={"Authorization":f"Bearer {openrouter_key}","Content-Type":"application/json","X-Title":"Mokivo AI Studio"}, json={"model":model,"messages":[{"role":"user","content":prompt}],"temperature":0.75,"max_tokens":2200})
                if res.status_code >= 400: raise HTTPException(502,"Gemini is busy and OpenRouter is unavailable. Try again.")
                body=res.json(); choices=body.get("choices",[]); answer=choices[0].get("message",{}).get("content","") if choices else ""
                if isinstance(answer,list): answer="\n".join(x.get("text","") for x in answer if isinstance(x,dict))
                if not str(answer).strip(): raise HTTPException(502,"The backup AI returned an empty response.")
                return JSONResponse({"text":str(answer).strip(),"provider":"OpenRouter","model":body.get("model",model),"learning_reels":learning_count})
            except HTTPException: raise
            except (httpx.HTTPError, ValueError, KeyError, IndexError): raise HTTPException(502,"Gemini and OpenRouter could not complete this request.")
        raise HTTPException(503,"Gemini is busy. Configure OPENROUTER_API_KEY for backup generation.")

    @router.get("/api/ai/drafts")
    def list_drafts(_=Depends(require_admin)):
        rows, _ = db("SELECT id,title,content,created_at FROM ai_drafts ORDER BY id DESC LIMIT 50", fetch=True)
        return {"drafts":[{"id":r[0],"title":r[1],"content":r[2],"created_at":str(r[3])} for r in rows]}

    @router.post("/api/ai/drafts")
    async def save_draft(request: Request, _=Depends(require_admin)):
        try: data=await request.json()
        except Exception: raise HTTPException(400,"Invalid JSON request.")
        title=str(data.get("title","Untitled draft")).strip()[:120] or "Untitled draft"
        content=str(data.get("content","")).strip(); kind=str(data.get("kind",""))[:80]
        if not content: raise HTTPException(400,"Draft content is empty.")
        if len(content)>30000: raise HTTPException(413,"Draft is too long to save.")
        db("INSERT INTO ai_drafts(title,content) VALUES(?,?)",(title,content))
        db("INSERT INTO ai_reel_scripts(title,content,kind) VALUES(?,?,?)",(title,content,kind))
        return {"ok":True}

    app.include_router(router)
