import html
import asyncio
import json
import os
import secrets
import time
from urllib.parse import quote
import websockets
from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#151b1a"><title>Mokivo · Jarvis</title>
<link rel="manifest" href="/manifest.webmanifest">
<style>
:root{color-scheme:dark;--bg:#111715;--panel:#19211e;--panel2:#202a26;--line:#303d37;--ink:#edf2ee;--muted:#a0afa5;--mint:#9cc7ad;--mint2:#c5dfcc;--warn:#e6c38a;--red:#df9993}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 50% -15%,#31473b66,transparent 55%),var(--bg);color:var(--ink);font:15px/1.55 Inter,system-ui,sans-serif}
button,input{font:inherit}button{cursor:pointer}button:disabled{opacity:.5;cursor:wait}
.shell{max-width:1040px;margin:auto;padding:20px 16px 36px}.top{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-bottom:22px}.brand{display:flex;align-items:center;gap:12px}.mark{width:42px;height:42px;border-radius:14px;background:#293a31;border:1px solid #50695a;display:grid;place-items:center;color:var(--mint2);font-weight:900;font-size:20px}.brand h1{font-size:17px;margin:0;letter-spacing:.2px}.brand p{margin:1px 0 0;color:var(--muted);font-size:12px}.status{border:1px solid var(--line);border-radius:30px;padding:7px 11px;color:var(--mint2);font-size:12px;display:flex;align-items:center;gap:7px}.dot{width:7px;height:7px;background:var(--mint);border-radius:50%;box-shadow:0 0 0 4px #9cc7ad18}.hero{padding:24px;border:1px solid var(--line);border-radius:24px;background:linear-gradient(140deg,#202d27,#19211e 70%);box-shadow:0 18px 50px #0003;position:relative;overflow:hidden;animation:rise .45s ease both}.hero:after{content:"";position:absolute;width:220px;height:220px;border:1px solid #b4d1bd22;border-radius:50%;right:-80px;top:-120px;box-shadow:0 0 0 25px #b4d1bd09,0 0 0 55px #b4d1bd06}.eyebrow{font-size:10px;letter-spacing:2px;color:var(--mint);font-weight:800}.hero h2{font-size:clamp(24px,5vw,36px);line-height:1.12;letter-spacing:-1px;margin:9px 0}.hero p{color:var(--muted);margin:0;max-width:590px}.grid{display:grid;grid-template-columns:1.25fr .75fr;gap:14px;margin-top:14px}.panel{background:#19211e;border:1px solid var(--line);border-radius:20px;padding:17px;min-width:0;animation:rise .45s ease both}.panel h3{font-size:14px;margin:0 0 12px}.chat{min-height:290px;max-height:480px;overflow:auto;display:flex;flex-direction:column;gap:10px;padding:4px 1px 12px}.bubble{max-width:92%;padding:12px 14px;border-radius:16px;white-space:pre-wrap;overflow-wrap:anywhere;animation:rise .22s ease both}.bubble.jarvis{background:#25332c;border:1px solid #3b5144;align-self:flex-start}.bubble.user{background:#344b3d;color:#f3f7f3;align-self:flex-end}.bubble small{display:block;color:#b4c5b9;font-size:10px;margin-bottom:4px;letter-spacing:.7px}.composer{display:flex;gap:8px;align-items:flex-end;border:1px solid #405046;border-radius:17px;padding:8px;background:#141b18}.composer input{flex:1;min-width:0;background:transparent;border:0;outline:0;color:var(--ink);padding:9px 5px}.iconbtn,.send,.action{border:1px solid var(--line);background:#26342d;color:var(--mint2);border-radius:12px;padding:10px 13px;transition:transform .16s,border-color .16s,background .16s}.iconbtn{min-width:42px}.send{background:#a7cdb4;color:#17221b;border-color:#a7cdb4;font-weight:800}.iconbtn:hover,.send:hover,.action:hover{transform:translateY(-2px);border-color:var(--mint)}.quick{display:flex;gap:7px;flex-wrap:wrap;margin-top:11px}.quick button{border:1px solid var(--line);background:#202a25;color:#c9d8cd;border-radius:30px;padding:7px 10px;font-size:11px}.side-stack{display:flex;flex-direction:column;gap:10px}.metric{display:flex;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid #2d3933}.metric:last-child{border:0}.metric span{color:var(--muted);font-size:12px}.metric strong{font-size:14px}.activity{display:flex;flex-direction:column;gap:8px}.event{display:flex;gap:10px;align-items:flex-start;font-size:12px;color:#c7d2ca}.event i{width:8px;height:8px;border-radius:50%;background:var(--mint);margin-top:5px;flex:0 0 auto}.event.error i{background:var(--red)}.event.wait i{background:var(--warn)}.muted{color:var(--muted);font-size:12px}.actionrow{display:flex;flex-wrap:wrap;gap:7px}.action{font-size:11px;padding:8px 10px}.permission{margin-top:12px;padding:12px;border:1px solid #5b5039;border-radius:14px;background:#2c291f;color:#e9d7b5;font-size:11px}.install{display:none}.footer{margin-top:14px;text-align:center;color:#7f9085;font-size:11px}
@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}@keyframes pulse{50%{opacity:.45}}.busy .dot{animation:pulse 1s infinite}
@media(max-width:760px){.shell{padding:13px 11px 28px}.grid{grid-template-columns:1fr}.hero{padding:20px}.chat{min-height:230px;max-height:420px}.status{font-size:10px}.top{margin-bottom:14px}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation:none!important;transition:none!important}}
</style></head>
<body><div class="shell">
<header class="top"><div class="brand"><div class="mark">M</div><div><h1>Mokivo</h1><p>Personal Instagram operations assistant</p></div></div><div class="status" id="systemStatus"><i class="dot"></i><span>Connecting</span></div></header>
<section class="hero"><div class="eyebrow">YOUR CONTROL CENTER</div><h2>Talk to Jarvis.</h2><p>Talk naturally about anything related to your work. Ask for scripts, strategy, research, analytics or automation in your own words. Jarvis should understand the intent, not require magic phrases.</p></section>
<div class="grid">
<section class="panel"><h3>Jarvis assistant</h3><div class="chat" id="chat" aria-live="polite"><div class="bubble jarvis"><small>JARVIS</small>I'm here. Talk normally — ask questions, think out loud, brainstorm, or tell me what you want done. You don't need exact commands.</div></div>
<form class="composer" id="commandForm"><button class="iconbtn" id="mic" type="button" title="Voice input. Microphone permission is requested by your browser." aria-label="Start voice input">🎙</button><input id="command" autocomplete="off" placeholder="Tell Jarvis what you need…" maxlength="700"><button class="send" id="send" type="submit">Send</button></form>
<div class="quick"><button data-command="Make me a Reel script using what has performed best">Make a script</button><button data-command="Analyse my latest Reel performance and learn">Analyse my Reels</button><button data-command="Show my automation status">System status</button><button data-command="Enable comment monitoring">Comment monitoring</button></div>
<div class="permission">Sensitive actions — such as enabling automatic public replies, sending messages or pausing automation — require a separate confirmation. Microphone access is controlled by Android/browser permissions.</div></section>
<aside class="side-stack">
<section class="panel"><h3>Learning engine</h3><div class="metric"><span>Reels in memory</span><strong id="reelCount">—</strong></div><div class="metric"><span>Tracked competitor profiles</span><strong id="competitorCount">—</strong></div><div class="metric"><span>Background learning</span><strong id="learningState">Checking…</strong></div><div class="metric"><span>Last learning run</span><strong id="lastRun">—</strong></div><p class="muted">Uses available account insights and public signals from profiles you track. Caption hooks can be analysed; spoken hooks need transcript access.</p><div class="actionrow"><button class="action" id="learnNow" title="Sync your Reels and tracked public competitor signals now.">Learn now</button><button class="action" id="refresh" title="Refresh system status without changing settings.">Refresh status</button></div></section>
<section class="panel"><h3>Automation & permissions</h3><div class="metric"><span>Comment review</span><strong id="commentState">—</strong></div><div class="metric"><span>Automatic replies</span><strong id="replyState">—</strong></div><div class="metric"><span>Jarvis background checks</span><strong id="automationState">—</strong></div><div class="metric"><span>Main DM automation</span><strong id="dmBotState">—</strong></div><div class="metric"><span>Public replies</span><strong id="publicState">—</strong></div><div class="actionrow"><button class="action" data-command="Enable comment monitoring">Review comments</button><button class="action" data-command="Enable automatic replies">Auto replies</button><button class="action" data-command="Pause automation">Pause automation</button></div></section>
<section class="panel"><h3>Comment approvals</h3><div id="approvals" class="activity"><div class="muted">No pending approvals.</div></div></section><section class="panel"><h3>Recent activity</h3><div class="activity" id="activity"><div class="event wait"><i></i><span>Waiting for the first status check.</span></div></div></section>
</aside></div><div class="footer">Mokivo runs only with the permissions and API access you grant. No hidden Instagram access.</div>
</div>
<script>
(()=>{const $=id=>document.getElementById(id),chat=$('chat'),input=$('command');let busy=false,recognition=null,listening=false,seenEvents=new Set();
function bubble(text,who='jarvis'){const el=document.createElement('div');el.className='bubble '+who;const label=document.createElement('small');label.textContent=who==='user'?'YOU':'JARVIS';el.append(label,document.createTextNode(text));chat.append(el);chat.scrollTop=chat.scrollHeight;return el}
function speak(text){/* Gemini Live supplies native speech; browser TTS intentionally disabled. */}
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined,cache:'no-store'});let data={};try{data=await r.json()}catch(e){}if(!r.ok)throw new Error(data.detail||'Request failed');return data}
function renderApprovals(items){const root=$('approvals');root.innerHTML='';if(!items.length){root.textContent='No pending approvals.';return;}items.forEach(item=>{const card=document.createElement('div');card.className='event wait';card.style.display='block';card.style.padding='10px 0';const who=document.createElement('strong');who.textContent='@'+(item.username||'unknown');const comment=document.createElement('div');comment.className='muted';comment.style.margin='4px 0';comment.textContent=item.comment_text||'';const reason=document.createElement('div');reason.className='muted';reason.textContent=item.reason||'Needs review';const reply=document.createElement('div');reply.style.margin='7px 0';reply.textContent='Suggested reply: '+(item.suggested_reply||'No draft');const actions=document.createElement('div');actions.className='actionrow';const approve=document.createElement('button');approve.className='action';approve.textContent='Approve & send';approve.disabled=!item.suggested_reply;approve.addEventListener('click',async()=>{if(!confirm('This will publish the suggested public reply to Instagram. Send it?'))return;approve.disabled=true;try{const result=await api('/api/comments/approvals/'+item.id+'/resolve',{decision:'approve'});addEvent(result.message||'Reply sent.');await refresh();}catch(e){addEvent(e.message,'error');approve.disabled=false;}});const reject=document.createElement('button');reject.className='action';reject.textContent='Reject';reject.addEventListener('click',async()=>{try{await api('/api/comments/approvals/'+item.id+'/resolve',{decision:'reject'});addEvent('Comment approval rejected.');await refresh();}catch(e){addEvent(e.message,'error');}});actions.append(approve,reject);card.append(who,comment,reason,reply,actions);root.append(card);});}
function addEvent(text,type=''){const el=document.createElement('div');el.className='event '+type;const dot=document.createElement('i'),span=document.createElement('span');span.textContent=text;el.append(dot,span);$('activity').prepend(el);while($('activity').children.length>5)$('activity').lastChild.remove()}
async function refresh(){try{const d=await api('/api/jarvis/status');$('systemStatus').innerHTML='<i class="dot"></i><span>System ready</span>';$('reelCount').textContent=d.reels??'—';$('competitorCount').textContent=d.competitors??'—';$('learningState').textContent=d.learning_enabled?'Scheduled':'Paused';$('lastRun').textContent=d.last_run||'Not yet';$('commentState').textContent=d.comments_enabled?'On':'Off';$('replyState').textContent=d.auto_replies_enabled?'On':'Off';$('automationState').textContent=d.automation_enabled?'On':'Off';$('dmBotState').textContent=d.bot_paused?'Paused':'On';$('publicState').textContent=d.public_replies?'On':'Off';renderApprovals(d.approvals||[]);(d.events||[]).forEach(x=>{const key=x.status+'|'+x.summary;if(!seenEvents.has(key)){seenEvents.add(key);addEvent(x.summary,x.status==='error'?'error':'');}});}catch(e){$('systemStatus').innerHTML='<span>Connection issue</span>';addEvent(e.message,'error')}}
async function runCommand(raw){const text=raw.trim();if(!text||busy)return;busy=true;$('send').disabled=true;$('systemStatus').classList.add('busy');bubble(text,'user');input.value='';let answer='';
try{
 const q=text.toLowerCase();
 if(/\b(script|reel script|hook|caption idea|make me a reel)\b/.test(q)){
   const topic=text.replace(/^(jarvis[,: ]*)/i,'').trim()||'Create a fresh Reel based on my strongest recent performance patterns';
   const d=await api('/api/ai/generate',{topic,kind:'Reel script + hook',language:'Natural Hindi',audience:'Indian Instagram audience',tone:'Engaging, natural and authentic',goal:'Improve watch time, shares and saves using actual account learning'});
   answer=d.text+'\n\nI used the saved performance memory ('+d.learning_reels+' Reels).';
   try{await api('/api/ai/drafts',{title:'Jarvis · '+topic.slice(0,90),content:d.text,kind:'Reel script + hook'});answer+='\n\nSaved this script to your content memory.';}catch(e){answer+='\n\nI could not save the draft: '+e.message;}
   addEvent('Generated a script using current Reel memory.');
 }else if(/\b(learn|analyse|analyze|sync|refresh|study)\b/.test(q)){
   const d=await api('/api/automation/run',{});
   answer=d.message||'Learning run completed.';addEvent(answer);
 }else if(/\b(status|how are|system|health|working)\b/.test(q)){
   const d=await api('/api/jarvis/status');answer='Here is the current status:\n• Reels in memory: '+d.reels+'\n• Competitor profiles tracked: '+d.competitors+'\n• Background learning: '+(d.learning_enabled?'scheduled':'paused')+'\n• Comment review: '+(d.comments_enabled?'on':'off')+'\n• Automatic replies: '+(d.auto_replies_enabled?'on':'off')+'\n• Jarvis automation: '+(d.automation_enabled?'on':'off')+'\n• Last run: '+(d.last_run||'not yet');
 }else if(/\b(show|list|view)\b/.test(q)&&/campaign/.test(q)){
   const d=await api('/api/jarvis/campaigns');answer=d.campaigns.length?d.campaigns.map(x=>x.keyword+' · '+(x.active?'active':'paused')+'\\n'+x.message).join('\\n\\n'):'No campaigns are configured.';
 }else if(/\b(add|create) campaign\b/i.test(text)){
   const m=text.match(/(?:add|create) campaign\\s+([A-Za-z0-9_ -]{1,40})\\s*:\\s*([\\s\\S]+)/i);
   if(!m)answer='Use: add campaign KEYWORD: your message';
   else if(!confirm('Add campaign '+m[1].trim().toUpperCase()+'? It may be used by your Instagram DM automation.'))answer='No campaign was added.';
   else{const d=await api('/api/jarvis/campaigns',{action:'add',keyword:m[1],message:m[2]});answer=d.message;}
 }else if(/\b(edit|update) campaign\b/i.test(text)){
   const m=text.match(/(?:edit|update) campaign\\s+([A-Za-z0-9_ -]{1,40})\\s*:\\s*([\\s\\S]+)/i);
   if(!m)answer='Use: edit campaign KEYWORD: replacement message';
   else if(!confirm('Replace the saved message for campaign '+m[1].trim().toUpperCase()+'?'))answer='No campaign was changed.';
   else{const d=await api('/api/jarvis/campaigns',{action:'update',keyword:m[1],message:m[2]});answer=d.message;}
 }else if(/\b(enable|disable|pause|delete) campaign\b/i.test(text)){
   const m=text.match(/(enable|disable|pause|delete) campaign\\s+([A-Za-z0-9_ -]{1,40})/i);
   if(!m)answer='Name the exact campaign keyword, e.g. disable campaign PRICE';
   else{const action=m[1].toLowerCase()==='pause'?'disable':m[1].toLowerCase();if(!confirm((action==='delete'?'Permanently delete':'Change')+' campaign '+m[2].trim().toUpperCase()+'?'))answer='No campaign was changed.';else{const d=await api('/api/jarvis/campaigns',{action,keyword:m[2]});answer=d.message;}}
 }else if(/\b(show|list|view)\b/.test(q)&&/posts|reels/.test(q)){
   const d=await api('/api/posts');answer=d.posts.length?d.posts.slice(0,20).map(x=>(x.enabled?'ON':'OFF')+' · '+x.media_type+' · '+x.post_id+' · '+(x.caption||'').slice(0,90)).join('\\n'):'No posts were returned by Instagram.';
 }else if(/\b(enable|disable) post\b/i.test(text)){
   const m=text.match(/(enable|disable) post\\s+([A-Za-z0-9_:-]{3,100})/i);
   if(!m)answer='Use: enable post POST_ID or disable post POST_ID';
   else if(!confirm((m[1].toLowerCase()==='enable'?'Enable':'Disable')+' automation for post '+m[2]+'?'))answer='No post setting was changed.';
   else{const d=await api('/api/posts/'+encodeURIComponent(m[2])+'/toggle',{enabled:m[1].toLowerCase()==='enable'});answer='Post automation '+(d.enabled?'enabled':'disabled')+'.';}
 else if(/\b(enable|turn on|start)\b/.test(q)&&/comment|review/.test(q)){
   if(!confirm('Permission request: allow Mokivo to monitor incoming Instagram comments and hold risky comments for review? No replies are sent by enabling monitoring alone.')){answer='Permission not granted. Comment monitoring remains unchanged.';}else{const d=await api('/api/comments/settings',{comments_enabled:true});answer='Comment monitoring is enabled. Automatic replies remain '+(d.auto_replies_enabled?'on':'off')+'.';}
 }else if(/\b(enable|turn on|start)\b/.test(q)&&/auto.?repl|automatic repl/.test(q)){
   if(!confirm('Permission request: allow AI to draft and automatically send low-risk public replies to Instagram comments? Risky or uncertain comments will still be held for approval.')){answer='Permission not granted. Automatic replies remain off.';}else{await api('/api/comments/settings',{comments_enabled:true,auto_replies_enabled:true});answer='Automatic replies are enabled. Risky comments will be held for approval.';}
 }else if(/\b(disable|turn off|stop)\b/.test(q)&&/auto.?repl|automatic repl/.test(q)){
   await api('/api/comments/settings',{auto_replies_enabled:false});answer='Automatic replies are off.';
 }else if(/\b(disable|turn off|stop)\b/.test(q)&&/comment|review/.test(q)){
   await api('/api/comments/settings',{comments_enabled:false});answer='Comment monitoring is off.';
 }else if(/\b(pause|stop)\b.*\bautomation\b/.test(q)&&!/dm automation|comment.?to.?dm/.test(q)){
   if(!confirm('Pause background learning and the Jarvis automation cycle? Existing comment-to-DM settings are not changed by this action.'))answer='No changes made.';else{await api('/api/automation/settings',{enabled:false});answer='Background automation paused.';}
 }else if(/\b(resume|enable|start)\b.*\bautomation\b/.test(q)&&!/dm automation|comment.?to.?dm/.test(q)){
   if(!confirm('Resume scheduled background learning and account analysis?'))answer='No changes made.';else{await api('/api/automation/settings',{enabled:true});answer='Background automation resumed.';}
 }else if(/\b(enable|turn on|start)\b/.test(q)&&/public replies?/.test(q)){
   if(!confirm('Permission request: allow Mokivo to post the configured public reply under eligible Instagram comments?'))answer='Permission not granted. Public replies remain unchanged.';else{await api('/api/jarvis/settings',{public_replies:true});answer='Public replies enabled.';}
 }else if(/\b(disable|turn off|stop)\b/.test(q)&&/public replies?/.test(q)){
   await api('/api/jarvis/settings',{public_replies:false});answer='Public replies disabled.';
 }else if(/\b(enable|turn on|start|resume)\b/.test(q)&&/dm automation|comment.?to.?dm/.test(q)){
   if(!confirm('Permission request: resume comment-to-DM automation? This may send Instagram DMs according to your existing keyword and fallback rules.'))answer='Permission not granted. DM automation remains unchanged.';else{await api('/api/jarvis/settings',{bot_paused:false});answer='Comment-to-DM automation resumed using your existing rules.';}
 }else if(/\b(disable|turn off|stop|pause)\b/.test(q)&&/dm automation|comment.?to.?dm/.test(q)){
   if(!confirm('Pause comment-to-DM automation? This stops automatic comment-triggered DMs and public replies handled by the main bot.'))answer='No changes made.';else{await api('/api/jarvis/settings',{bot_paused:true});answer='Comment-to-DM automation paused.';}
 }else if(/\b(public reply|dm automation|campaign|post manager)\b/.test(q)){
   answer='I can control comment monitoring, low-risk auto replies, public replies and the main DM automation. Campaign editing and per-post controls are the next integration step.';
 }else{
   answer='I can make scripts, analyse and learn from your Reels, check system status, manage comments, public replies and DM automation. Try: “Make me a Reel script” or “Analyse my Reels”.';
 }
 bubble(answer);if(answer.length<800)speak(answer);await refresh();
}catch(e){answer='I could not complete that: '+e.message;bubble(answer);addEvent(answer,'error');}
finally{busy=false;$('send').disabled=false;$('systemStatus').classList.remove('busy');input.focus();}
}
$('commandForm').addEventListener('submit',e=>{e.preventDefault();runCommand(input.value)});
document.querySelectorAll('[data-command]').forEach(b=>b.addEventListener('click',()=>runCommand(b.dataset.command)));
$('learnNow').addEventListener('click',()=>runCommand('Analyse my Reels and learn from their hooks'));
$('refresh').addEventListener('click',refresh);
let liveSocket=null,micStream=null,audioContext=null,processor=null,playCursor=0,voiceTicketBusy=false;
function pcmBase64(float32){const pcm=new Int16Array(float32.length);for(let i=0;i<float32.length;i++){const s=Math.max(-1,Math.min(1,float32[i]));pcm[i]=s<0?s*32768:s*32767;}let binary='';const bytes=new Uint8Array(pcm.buffer);for(let i=0;i<bytes.length;i++)binary+=String.fromCharCode(bytes[i]);return btoa(binary)}
function playGeminiAudio(b64){const raw=atob(b64),bytes=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);const pcm=new Int16Array(bytes.buffer);const buffer=audioContext.createBuffer(1,pcm.length,24000);const channel=buffer.getChannelData(0);for(let i=0;i<pcm.length;i++)channel[i]=pcm[i]/32768;const source=audioContext.createBufferSource();source.buffer=buffer;source.connect(audioContext.destination);const now=audioContext.currentTime;playCursor=Math.max(playCursor,now);source.start(playCursor);playCursor+=buffer.duration}
async function stopGeminiVoice(){if(processor){processor.disconnect();processor.onaudioprocess=null;processor=null}if(micStream){micStream.getTracks().forEach(t=>t.stop());micStream=null}if(liveSocket){liveSocket.close();liveSocket=null}if(audioContext){await audioContext.close().catch(()=>{});audioContext=null}playCursor=0;listening=false;$('mic').textContent='🎙';$('mic').title='Start natural Gemini voice conversation'}
async function startGeminiVoice(){if(voiceTicketBusy||listening)return;voiceTicketBusy=true;try{const ticketData=await api('/api/jarvis/voice-ticket',{});micStream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:true}});audioContext=new AudioContext({sampleRate:16000});await audioContext.resume();const proto=location.protocol==='https:'?'wss:':'ws:';liveSocket=new WebSocket(proto+'//'+location.host+'/api/jarvis/live?ticket='+encodeURIComponent(ticketData.ticket));liveSocket.onopen=()=>{liveSocket.send(JSON.stringify({setup:{model:'models/gemini-2.5-flash-native-audio-preview-12-2025',generationConfig:{responseModalities:['AUDIO'],speechConfig:{voiceConfig:{prebuiltVoiceConfig:{voiceName:'Aoede'}}}},systemInstruction:{parts:[{text:'You are Jarvis, a capable, open-ended personal assistant inside Mokivo, inspired by the natural conversational feel of a cinematic AI assistant. You are not a command parser or customer-support bot. Listen to the user's complete thought, follow context across turns, ask a brief clarifying question only when needed, and respond naturally. Understand Hindi, Hinglish and English; reply in the language the user uses. The user may talk casually, change topics, think aloud, or describe a goal without using a fixed command phrase. Help with general conversation as well as Instagram strategy, content, research, analytics and Mokivo operations. Never pretend you can access or control something unless the app actually provides that capability. Never claim an action succeeded until its tool/API confirms it. Before sending DMs, public replies, publishing, deleting, or changing sensitive settings, explain the exact action and obtain explicit confirmation. Never reveal secrets.'}]},inputAudioTranscription:{},outputAudioTranscription:{}}));const source=audioContext.createMediaStreamSource(micStream);processor=audioContext.createScriptProcessor(4096,1,1);processor.onaudioprocess=e=>{if(liveSocket&&liveSocket.readyState===WebSocket.OPEN){liveSocket.send(JSON.stringify({realtimeInput:{audio:{mimeType:'audio/pcm;rate=16000',data:pcmBase64(e.inputBuffer.getChannelData(0))}}}))}};source.connect(processor);processor.connect(audioContext.destination);listening=true;$('mic').textContent='■';$('mic').title='Stop Gemini voice conversation';bubble('I'm listening. Talk naturally, pause when you want me to respond, and interrupt me whenever you need. Tap ■ to end the voice session.')} ;liveSocket.onmessage=e=>{try{const d=JSON.parse(e.data);const sc=d.serverContent||{};if(sc.inputTranscription?.text){const t=sc.inputTranscription.text.trim();if(t)bubble(t,'user')}for(const p of sc.modelTurn?.parts||[]){if(p.inlineData?.data&&p.inlineData.mimeType?.startsWith('audio/pcm'))playGeminiAudio(p.inlineData.data);if(p.text)bubble(p.text)}if(sc.interrupted){playCursor=audioContext?.currentTime||0}}catch(err){addEvent('Could not read Gemini audio response: '+err.message,'error')}};liveSocket.onerror=()=>bubble('Gemini connection failed. Check the API key and try again.');liveSocket.onclose=()=>{if(listening)stopGeminiVoice()};}catch(e){await stopGeminiVoice();bubble('Could not start Gemini voice: '+e.message)}finally{voiceTicketBusy=false}}
$('mic').addEventListener('click',()=>listening?stopGeminiVoice():startGeminiVoice());
let installEvent=null;window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installEvent=e;const b=document.createElement('button');b.className='action';b.textContent='Install Mokivo';b.onclick=async()=>{installEvent.prompt();await installEvent.userChoice;installEvent=null;b.remove()};document.querySelector('.top').append(b)});
if('serviceWorker'in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('/service-worker.js').catch(()=>{}));
refresh();setInterval(refresh,45000);
})();
</script></body></html>"""


def install_jarvis_hub(app, db, require_admin):
    router = APIRouter()

    @router.get("/jarvis", response_class=HTMLResponse)
    def jarvis_page(_=Depends(require_admin)):
        return HTMLResponse(PAGE)

    @router.get("/api/jarvis/status")
    def jarvis_status(_=Depends(require_admin)):
        def scalar(sql, args=()):
            rows, _ = db(sql, args, True)
            return rows[0][0] if rows else 0
        reels = scalar("SELECT COUNT(*) FROM ai_reel_memory")
        try:
            competitors = scalar("SELECT COUNT(*) FROM mokivo_competitors")
        except Exception:
            competitors = 0
        try:
            comments_enabled = scalar("SELECT value FROM mokivo_comment_settings WHERE name=?", ("comments_enabled",)) == "1"
            auto_replies_enabled = scalar("SELECT value FROM mokivo_comment_settings WHERE name=?", ("auto_replies_enabled",)) == "1"
        except Exception:
            comments_enabled = auto_replies_enabled = False
        try:
            automation_enabled = scalar("SELECT value FROM mokivo_automation_settings WHERE name=?", ("enabled",)) == "1"
            runs, _ = db("SELECT status,summary,created_at FROM mokivo_automation_runs ORDER BY id DESC LIMIT 4", fetch=True)
        except Exception:
            automation_enabled, runs = False, []
        events = [{"status": str(r[0] or ""), "summary": str(r[1] or "")[:180]} for r in runs]
        last_run = str(runs[0][2])[:16] if runs else ""
        approvals = []
        try:
            approval_rows, _ = db("SELECT id,username,comment_text,reason,suggested_reply FROM mokivo_comment_approvals WHERE status='pending' ORDER BY id DESC LIMIT 8", fetch=True)
            approvals = [{"id":int(x[0]),"username":str(x[1] or ""),"comment_text":str(x[2] or "")[:500],"reason":str(x[3] or "")[:180],"suggested_reply":str(x[4] or "")[:500]} for x in approval_rows]
        except Exception:
            approvals = []
        def app_setting(name, default="0"):
            rows, _ = db("SELECT value FROM settings WHERE name=?", (name,), True)
            return rows[0][0] if rows else default
        bot_paused = app_setting("paused", "0") == "1"
        public_replies = app_setting("public_replies", "0") == "1"
        dm_mode = app_setting("dm_mode", "both")
        return {
            "reels": int(reels or 0),
            "competitors": int(competitors or 0),
            "comments_enabled": comments_enabled,
            "auto_replies_enabled": auto_replies_enabled,
            "automation_enabled": automation_enabled,
            "learning_enabled": automation_enabled,
            "last_run": last_run,
            "events": events,
            "approvals": approvals,
            "bot_paused": bot_paused,
            "public_replies": public_replies,
            "dm_mode": dm_mode,
        }

    @router.post("/api/jarvis/settings")
    async def update_bot_settings(request: Request, _=Depends(require_admin)):
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(400, "Send valid JSON.")
        allowed = {"bot_paused": ("paused", bool), "public_replies": ("public_replies", bool)}
        changed = {}
        for key, (setting_name, expected) in allowed.items():
            if key in body:
                if not isinstance(body[key], expected):
                    raise HTTPException(400, f"{key} must be true or false.")
                value = "1" if body[key] else "0"
                db("INSERT INTO settings(name,value) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value", (setting_name, value))
                changed[key] = body[key]
        if "dm_mode" in body:
            mode = str(body["dm_mode"]).lower()
            if mode not in ("both", "keywords"):
                raise HTTPException(400, "dm_mode must be both or keywords.")
            db("INSERT INTO settings(name,value) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value", ("dm_mode", mode))
            changed["dm_mode"] = mode
        if not changed:
            raise HTTPException(400, "No supported settings were supplied.")
        return {"ok": True, "changed": changed}


    @router.get("/api/jarvis/campaigns")
    def jarvis_campaigns(_=Depends(require_admin)):
        rows, _ = db("SELECT id,keyword,message,active FROM campaigns ORDER BY keyword", fetch=True)
        return {"campaigns":[{"id":int(r[0]),"keyword":str(r[1]),"message":str(r[2]),"active":bool(r[3])} for r in rows]}

    @router.post("/api/jarvis/campaigns")
    async def jarvis_campaign_action(request: Request, _=Depends(require_admin)):
        try: body = await request.json()
        except Exception: raise HTTPException(400, "Send valid JSON.")
        action = str(body.get("action") or "").lower()
        keyword = str(body.get("keyword") or "").strip().upper()
        message = str(body.get("message") or "").strip()
        if not keyword or len(keyword) > 40: raise HTTPException(400, "Provide the exact campaign keyword.")
        rows, _ = db("SELECT id FROM campaigns WHERE keyword=?", (keyword,), True)
        if action == "add":
            if not message: raise HTTPException(400, "A campaign message is required.")
            try: db("INSERT INTO campaigns(keyword,message,active) VALUES(?,?,1)", (keyword,message))
            except Exception: raise HTTPException(409, "That campaign keyword already exists.")
            return {"ok":True,"message":f"Campaign {keyword} added."}
        if not rows: raise HTTPException(404, f"Campaign {keyword} was not found.")
        campaign_id = rows[0][0]
        if action == "update":
            if not message: raise HTTPException(400, "A replacement message is required.")
            db("UPDATE campaigns SET message=? WHERE id=?", (message,campaign_id))
        elif action == "enable": db("UPDATE campaigns SET active=1 WHERE id=?", (campaign_id,))
        elif action == "disable": db("UPDATE campaigns SET active=0 WHERE id=?", (campaign_id,))
        elif action == "delete": db("DELETE FROM campaigns WHERE id=?", (campaign_id,))
        else: raise HTTPException(400, "Supported campaign actions: add, update, enable, disable, delete.")
        verb = {"update":"updated","enable":"enabled","disable":"disabled","delete":"deleted"}[action]
        return {"ok":True,"message":f"Campaign {keyword} {verb}."}

    voice_tickets = {}
    @router.post("/api/jarvis/voice-ticket")
    def create_voice_ticket(_=Depends(require_admin)):
        if not os.getenv("GEMINI_API_KEY", "").strip():
            raise HTTPException(503, "Gemini voice is not configured yet. Add GEMINI_API_KEY to the test service environment.")
        token = secrets.token_urlsafe(32)
        voice_tickets[token] = time.time() + 60
        return {"ticket": token, "expires_in": 60}

    @router.websocket("/api/jarvis/live")
    async def gemini_live_proxy(websocket: WebSocket):
        ticket = websocket.query_params.get("ticket", "")
        expires = voice_tickets.pop(ticket, 0)
        if not ticket or expires < time.time():
            await websocket.close(code=4401, reason="Voice session expired. Reconnect from Jarvis.")
            return
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            await websocket.close(code=1011, reason="Gemini voice is not configured.")
            return
        await websocket.accept()
        upstream_url = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key=" + quote(api_key, safe="")
        try:
            async with websockets.connect(upstream_url, max_size=None, ping_interval=20, ping_timeout=20) as upstream:
                async def client_to_gemini():
                    while True:
                        message = await websocket.receive_text()
                        await upstream.send(message)
                async def gemini_to_client():
                    async for message in upstream:
                        await websocket.send_text(message if isinstance(message, str) else message.decode("utf-8"))
                tasks = [asyncio.create_task(client_to_gemini()), asyncio.create_task(gemini_to_client())]
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
        except (WebSocketDisconnect, websockets.exceptions.ConnectionClosed):
            pass
        except Exception:
            try:
                await websocket.close(code=1011, reason="Gemini Live connection failed.")
            except Exception:
                pass

    app.include_router(router)
