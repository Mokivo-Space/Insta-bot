"""Mokivo AI Studio add-on: Gemini primary, OpenRouter fallback.
Install after app, db and require_admin are defined in main.py:
    from ai_studio import install_ai_studio
    install_ai_studio(app, db, require_admin)
Set GEMINI_API_KEY and/or OPENROUTER_API_KEY in Render. Never expose keys to frontend.
"""
import os
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

PAGE = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mokivo AI Studio</title>
<style>
:root{color-scheme:dark;--bg:#090b12;--panel:#141b2b;--line:#30394e;--muted:#aab3c5;--text:#f4f6fb;--accent:#a78bfa;--cyan:#67e8f9}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 10% 0%,#25204b 0,transparent 40%),var(--bg);color:var(--text);font:15px/1.5 system-ui,sans-serif}.wrap{max-width:980px;margin:auto;padding:26px 16px 60px}.top{display:flex;justify-content:space-between;gap:12px;margin-bottom:24px}.brand{font-weight:800}.brand span{color:var(--cyan)}.pill{border:1px solid var(--line);border-radius:99px;padding:6px 10px;color:var(--muted);font-size:12px}h1{font-size:clamp(30px,6vw,48px);line-height:1.06;margin:0 0 10px;letter-spacing:-1.5px}.sub{color:var(--muted);max-width:650px;margin:0 0 25px}.layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:16px}.panel{background:linear-gradient(145deg,rgba(24,31,49,.96),rgba(14,18,30,.97));border:1px solid var(--line);border-radius:18px;padding:18px;box-shadow:0 14px 40px #0003}.panel h2{font-size:17px;margin:0 0 15px}.field{margin:0 0 13px}label{display:block;font-size:12px;color:var(--muted);margin-bottom:6px}input,select,textarea{width:100%;background:#0b101c;color:var(--text);border:1px solid #30394e;border-radius:10px;padding:11px 12px;font:inherit;outline:none}input:focus,select:focus,textarea:focus{border-color:var(--accent)}textarea{min-height:300px;resize:vertical}.row{display:grid;grid-template-columns:1fr 1fr;gap:10px}.btn{border:0;border-radius:10px;padding:11px 15px;font-weight:750;background:linear-gradient(100deg,var(--accent),var(--cyan));color:#0b0d17;cursor:pointer}.btn:disabled{opacity:.5;cursor:wait}.btn.alt{background:#202a3e;color:var(--text);border:1px solid #34405a}.actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:12px}.status{font-size:12px;color:var(--muted);min-height:20px;margin-top:9px}.drafts{margin-top:16px}.draft{padding:10px;border:1px solid var(--line);border-radius:10px;margin-top:8px;display:flex;justify-content:space-between;gap:10px;align-items:center}.draft button{background:#202a3e;border:1px solid #34405a;color:var(--text);border-radius:8px;padding:7px 10px}.small{font-size:12px;color:var(--muted)}@media(max-width:760px){.layout{grid-template-columns:1fr}.wrap{padding-top:18px}}
</style></head><body><main class="wrap"><div class="top"><div class="brand">MOKIVO <span>SPACE</span> / AI STUDIO</div><div class="pill">SEMI-AUTONOMOUS · HUMAN APPROVAL</div></div>
<h1>Make content.<br><span style="color:var(--cyan)">Not guesswork.</span></h1><p class="sub">Generate Instagram hooks, Reel scripts, captions and content ideas. Mokivo prepares the work; you review and decide what gets published.</p>
<div class="layout"><section class="panel"><h2>01 / Create content</h2><div class="field"><label for="topic">Topic or product</label><input id="topic" maxlength="500" placeholder="e.g. 3 mistakes small businesses make on Instagram"></div>
<div class="row"><div class="field"><label for="kind">Content type</label><select id="kind"><option>Reel script + hook</option><option>Caption + hashtags</option><option>Content ideas</option><option>Carousel outline</option><option>Story sequence</option><option>Full content pack</option></select></div><div class="field"><label for="language">Language</label><select id="language"><option>Natural Hindi</option><option>Hinglish</option><option>English</option></select></div></div>
<div class="row"><div class="field"><label for="audience">Target audience</label><input id="audience" maxlength="180" value="Indian Instagram audience"></div><div class="field"><label for="tone">Tone</label><select id="tone"><option>Engaging and natural</option><option>Funny and relatable</option><option>Professional and trustworthy</option><option>Emotional storytelling</option><option>Bold and direct</option></select></div></div>
<div class="field"><label for="goal">Goal (optional)</label><input id="goal" maxlength="180" placeholder="e.g. comments, leads, profile visits"></div><button class="btn" id="generate">Generate with Mokivo AI ↗</button><div class="status" id="status" role="status"></div></section>
<section class="panel"><h2>02 / Review your draft</h2><textarea id="output" placeholder="Your generated content will appear here. Edit before saving." spellcheck="true"></textarea><div class="actions"><button class="btn" id="save">Save draft</button><button class="btn alt" id="copy">Copy text</button><button class="btn alt" id="clear">Clear</button></div><div class="status" id="saveStatus"></div><div class="drafts"><h2>Saved drafts</h2><div id="draftList" class="small">Loading drafts…</div></div></section></div><p class="small" style="margin-top:18px">Mokivo AI does not publish, delete, or send messages automatically. Review generated text before using it.</p></main>
<script>
const $=id=>document.getElementById(id);let busy=false;async function api(path,options={}){const r=await fetch(path,{...options,headers:{'Content-Type':'application/json',...(options.headers||{})}});let d={};try{d=await r.json()}catch{}if(!r.ok)throw new Error(d.detail||'Request failed ('+r.status+')');return d}
$('generate').onclick=async()=>{if(busy)return;const topic=$('topic').value.trim();if(!topic){$('status').textContent='Enter a topic first.';return}busy=true;$('generate').disabled=true;$('status').textContent='Mokivo is preparing your content…';try{const d=await api('/api/ai/generate',{method:'POST',body:JSON.stringify({topic,kind:$('kind').value,language:$('language').value,audience:$('audience').value,tone:$('tone').value,goal:$('goal').value})});$('output').value=d.text||'';$('status').textContent='Generated using '+(d.provider||'AI')+'. Review and edit before saving.'}catch(e){$('status').textContent=e.message}finally{busy=false;$('generate').disabled=false}};
$('save').onclick=async()=>{const content=$('output').value.trim();if(!content){$('saveStatus').textContent='Nothing to save yet.';return}try{await api('/api/ai/drafts',{method:'POST',body:JSON.stringify({title:$('topic').value.trim().slice(0,120)||'Untitled draft',content})});$('saveStatus').textContent='Draft saved.';loadDrafts()}catch(e){$('saveStatus').textContent=e.message}};
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('output').value);$('saveStatus').textContent='Copied.'}catch(e){$('saveStatus').textContent='Select the text and copy it manually.'}};$('clear').onclick=()=>{$('output').value='';$('saveStatus').textContent=''};
async function loadDrafts(){try{const d=await api('/api/ai/drafts');const root=$('draftList');root.replaceChildren();if(!d.drafts.length){root.textContent='No saved drafts yet.';return}d.drafts.forEach(x=>{const row=document.createElement('div');row.className='draft';const title=document.createElement('span');title.textContent=x.title+' · '+x.created_at;const b=document.createElement('button');b.textContent='Open';b.onclick=()=>{$('output').value=x.content;window.scrollTo({top:document.body.scrollHeight,behavior:'smooth'})};row.append(title,b);root.append(row)})}catch(e){$('draftList').textContent=e.message}}loadDrafts();
</script></body></html>'''


def install_ai_studio(app, db, require_admin):
    """Register AI Studio routes on the existing FastAPI application."""
    router = APIRouter()
    database_url = os.getenv("DATABASE_URL", "").strip()
    db("CREATE TABLE IF NOT EXISTS ai_drafts (id " + ("SERIAL" if database_url else "INTEGER") +
       " PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")

    @router.get("/ai-studio", response_class=HTMLResponse)
    def ai_studio_page(_=Depends(require_admin)):
        return HTMLResponse(PAGE)

    @router.post("/api/ai/generate")
    async def generate_content(request: Request, _=Depends(require_admin)):
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        if not gemini_key and not openrouter_key:
            raise HTTPException(503, "Add GEMINI_API_KEY or OPENROUTER_API_KEY in Render environment.")
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(400, "Invalid JSON request.")
        topic = str(data.get("topic", "")).strip()[:500]
        if not topic:
            raise HTTPException(400, "Please enter a topic.")
        kind = str(data.get("kind", "Reel script + hook"))[:80]
        language = str(data.get("language", "Natural Hindi"))[:40]
        audience = str(data.get("audience", "Indian Instagram audience"))[:180]
        tone = str(data.get("tone", "Engaging and natural"))[:80]
        goal = str(data.get("goal", ""))[:180]
        prompt = (
            "You are Mokivo AI, a practical Instagram content strategist for Indian creators and small businesses. "
            "Create original, specific, useful content. Avoid fake claims, engagement bait, generic filler and invented facts. "
            "For Reels include a strong first-2-second hook, spoken script, visual/action suggestions, CTA and approximate duration. "
            "For captions include a natural caption, relevant hashtags and CTA. Clearly label sections. "
            "Return plain text only, in the requested language. Do not claim to have posted anything.\n\n"
            f"Topic: {topic}\nContent type: {kind}\nLanguage: {language}\nAudience: {audience}\nTone: {tone}\nGoal: {goal or 'Not specified'}"
        )

        # Primary provider. Short timeout means an overloaded Gemini quickly falls back.
        if gemini_key:
            model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            payload = {"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"temperature": 0.8, "maxOutputTokens": 1800}}
            try:
                async with httpx.AsyncClient(timeout=12) as client:
                    response = await client.post(url, headers={"x-goog-api-key": gemini_key}, json=payload)
                if response.status_code < 400:
                    body = response.json()
                    parts = body.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    answer = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                    if answer:
                        return JSONResponse({"text": answer, "provider": "Gemini", "model": model})
            except (httpx.HTTPError, ValueError, KeyError, IndexError):
                pass

        # Backup provider. openrouter/free dynamically routes to an available free model.
        if openrouter_key:
            model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
            payload = {"model": model, "messages": [{"role": "user", "content": prompt}],
                       "temperature": 0.8, "max_tokens": 1800}
            try:
                async with httpx.AsyncClient(timeout=35) as client:
                    response = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={"Authorization": f"Bearer {openrouter_key}", "Content-Type": "application/json",
                                 "X-Title": "Mokivo AI Studio"}, json=payload)
                if response.status_code >= 400:
                    raise HTTPException(502, "Gemini is busy and OpenRouter is unavailable right now. Please try again.")
                body = response.json()
                choices = body.get("choices", [])
                answer = choices[0].get("message", {}).get("content", "") if choices else ""
                if isinstance(answer, list):
                    answer = "\n".join(part.get("text", "") for part in answer if isinstance(part, dict))
                if not str(answer).strip():
                    raise HTTPException(502, "The backup AI returned an empty response. Please try again.")
                return JSONResponse({"text": str(answer).strip(), "provider": "OpenRouter", "model": body.get("model", model)})
            except HTTPException:
                raise
            except (httpx.HTTPError, ValueError, KeyError, IndexError):
                raise HTTPException(502, "Gemini and OpenRouter could not complete this request. Please try again.")
        raise HTTPException(503, "Gemini is busy. Configure OPENROUTER_API_KEY for backup generation.")

    @router.get("/api/ai/drafts")
    def list_drafts(_=Depends(require_admin)):
        rows, _count = db("SELECT id, title, content, created_at FROM ai_drafts ORDER BY id DESC LIMIT 50", fetch=True)
        return JSONResponse({"drafts": [{"id": r[0], "title": r[1], "content": r[2], "created_at": str(r[3])} for r in rows]})

    @router.post("/api/ai/drafts")
    async def save_draft(request: Request, _=Depends(require_admin)):
        try:
            data = await request.json()
        except Exception:
            raise HTTPException(400, "Invalid JSON request.")
        title = str(data.get("title", "Untitled draft")).strip()[:120] or "Untitled draft"
        content = str(data.get("content", "")).strip()
        if not content:
            raise HTTPException(400, "Draft content is empty.")
        if len(content) > 30000:
            raise HTTPException(413, "Draft is too long to save.")
        db("INSERT INTO ai_drafts(title,content) VALUES(?,?)", (title, content))
        return JSONResponse({"ok": True})

    app.include_router(router)
