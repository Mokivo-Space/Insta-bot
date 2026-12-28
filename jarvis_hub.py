import html
import hashlib
import asyncio
import json
import os
import secrets
import time
from urllib.parse import quote
import websockets
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response
import base64


PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#09070a"><title>Mokivo · Jarvis</title>
<link rel="manifest" href="/manifest.webmanifest">
<style>
:root{color-scheme:dark;--bg:#0b0709;--panel:#180d12;--panel2:#241018;--line:#48202b;--ink:#fff1f4;--muted:#b9a5ac;--mint:#ed3155;--mint2:#ff91a4;--warn:#f0c17f;--red:#ff687c}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 50% -15%,#65172b77,transparent 55%),var(--bg);color:var(--ink);font:15px/1.55 Inter,system-ui,sans-serif}
button,input{font:inherit}button{cursor:pointer}button:disabled{opacity:.5;cursor:wait}
.shell{max-width:1040px;margin:auto;padding:20px 16px 36px}.top{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-bottom:22px}.brand{display:flex;align-items:center;gap:12px}.mark{width:42px;height:42px;border-radius:14px;background:#f4f5f3;border:1px solid #8d2941;display:grid;place-items:center;overflow:hidden;flex:0 0 42px}.mark img{width:100%;height:100%;object-fit:contain;display:block}.brand h1{font-size:17px;margin:0;letter-spacing:.2px}.brand p{margin:1px 0 0;color:var(--muted);font-size:12px}.status{border:1px solid var(--line);border-radius:30px;padding:7px 11px;color:var(--mint2);font-size:12px;display:flex;align-items:center;gap:7px}@keyframes mokivoPulse{0%,100%{box-shadow:0 0 0 4px #ed315522}50%{box-shadow:0 0 0 9px #ed31550a}}.dot{width:7px;height:7px;background:var(--mint);border-radius:50%;box-shadow:0 0 0 4px #ed315522;animation:mokivoPulse 2.2s ease-in-out infinite}.hero{padding:24px;border:1px solid var(--line);border-radius:24px;background:linear-gradient(140deg,#241018,#180d12 70%);box-shadow:0 18px 50px #0003;position:relative;overflow:hidden;animation:rise .45s ease both}.hero:after{content:"";position:absolute;width:220px;height:220px;border:1px solid #ed315522;border-radius:50%;right:-80px;top:-120px;box-shadow:0 0 0 25px #ed315509,0 0 0 55px #ed315506}.eyebrow{font-size:10px;letter-spacing:2px;color:var(--mint);font-weight:800}.hero h2{font-size:clamp(24px,5vw,36px);line-height:1.12;letter-spacing:-1px;margin:9px 0}.hero p{color:var(--muted);margin:0;max-width:590px}.grid{display:grid;grid-template-columns:1.25fr .75fr;gap:14px;margin-top:14px}.panel{background:#180d12;border:1px solid var(--line);border-radius:20px;padding:17px;min-width:0;animation:rise .45s ease both}.panel h3{font-size:14px;margin:0 0 12px}.chat{min-height:290px;max-height:480px;overflow:auto;display:flex;flex-direction:column;gap:10px;padding:4px 1px 12px}.bubble{max-width:92%;padding:12px 14px;border-radius:16px;white-space:pre-wrap;overflow-wrap:anywhere;animation:rise .22s ease both}.bubble.jarvis{background:#2a111b;border:1px solid #48202b;align-self:flex-start}.bubble.user{background:#35101d;color:#fff1f4;align-self:flex-end}.bubble small{display:block;color:#b9a5ac;font-size:10px;margin-bottom:4px;letter-spacing:.7px}.composer{display:flex;gap:8px;align-items:flex-end;border:1px solid #48202b;border-radius:17px;padding:8px;background:#10090d}.composer input{flex:1;min-width:0;background:transparent;border:0;outline:0;color:var(--ink);padding:9px 5px}.iconbtn,.send,.action{border:1px solid var(--line);background:#29131d;color:var(--mint2);border-radius:12px;padding:10px 13px;transition:transform .16s,border-color .16s,background .16s}.iconbtn{min-width:42px}.send{background:#ed3155;color:#fff1f4;border-color:#ed3155;font-weight:800}.iconbtn:hover,.send:hover,.action:hover{transform:translateY(-2px);border-color:var(--mint)}.quick{display:flex;gap:7px;flex-wrap:wrap;margin-top:11px}.quick button{border:1px solid var(--line);background:#241018;color:#ffdce4;border-radius:30px;padding:7px 10px;font-size:11px}.side-stack{display:flex;flex-direction:column;gap:10px}.metric{display:flex;justify-content:space-between;gap:10px;padding:10px 0;border-bottom:1px solid #2d3933}.metric:last-child{border:0}.metric span{color:var(--muted);font-size:12px}.metric strong{font-size:14px}.activity{display:flex;flex-direction:column;gap:8px}.event{display:flex;gap:10px;align-items:flex-start;font-size:12px;color:#c7d2ca}.event i{width:8px;height:8px;border-radius:50%;background:var(--mint);margin-top:5px;flex:0 0 auto}.event.error i{background:var(--red)}.event.wait i{background:var(--warn)}.muted{color:var(--muted);font-size:12px}.actionrow{display:flex;flex-wrap:wrap;gap:7px}.action{font-size:11px;padding:8px 10px}.permission{margin-top:12px;padding:12px;border:1px solid #5b5039;border-radius:14px;background:#2c291f;color:#e9d7b5;font-size:11px}.install{display:none}.footer{margin-top:14px;text-align:center;color:#7f9085;font-size:11px}
@keyframes rise{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}@keyframes pulse{50%{opacity:.45}}.busy .dot{animation:pulse 1s infinite}
@media(max-width:760px){.shell{padding:13px 11px 28px}.grid{grid-template-columns:1fr}.hero{padding:20px}.chat{min-height:230px;max-height:420px}.status{font-size:10px}.top{margin-bottom:14px}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation:none!important;transition:none!important}}

/* Mokivo red/black identity */
:root{color-scheme:dark;--bg:#09070a;--panel:#160d11;--panel2:#211117;--line:#48202b;--ink:#fff0f2;--muted:#b8a5aa;--mint:#ff405b;--mint2:#ffd3da;--warn:#ffc078;--red:#ff7182}
html,body{background-color:#09070a}
body{background-image:radial-gradient(ellipse at 50% -18%,#64132688,transparent 57%),radial-gradient(ellipse at 100% 35%,#310b1880,transparent 46%),linear-gradient(145deg,#08070a,#12090e 52%,#08070a);background-size:150% 150%;animation:emberShift 18s ease-in-out infinite}
.hero{background:linear-gradient(125deg,#310d18,#170b10 52%,#260b15);background-size:220% 220%;border-color:#682536;box-shadow:0 18px 50px #0008,0 0 28px #d51e4430;animation:rise .45s ease both,emberShift 12s ease-in-out infinite}
.hero:after{border-color:#ff536a38;box-shadow:0 0 0 25px #ff536a12,0 0 0 55px #ff536a0a,0 0 42px #ff304c24;animation:redPulse 4s ease-in-out infinite}
.eyebrow,.status{color:#ffb5c0}.status{border-color:#6b2635;background:#1b0c12}
.dot{background:#ff405b;box-shadow:0 0 0 4px #ff405b22,0 0 14px #ff405b88;animation:redPulse 2.4s ease-in-out infinite}
.panel{background:linear-gradient(145deg,#1b1015,#120b0f 75%);border-color:#48202b;box-shadow:0 10px 28px #0004}
.bubble.jarvis{background:linear-gradient(135deg,#2a111a,#1b0d12);border-color:#642536}
.bubble.user{background:linear-gradient(135deg,#681b30,#3b101d);color:#fff5f6}
.composer,.reference-panel{background:#110a0e!important;border-color:#5b2634!important}
.iconbtn,.action,.quick button{background:linear-gradient(135deg,#32131e,#1d0d13);border-color:#572333;color:#ffd2d9}
.send{background:linear-gradient(110deg,#ff304f,#c91439);border-color:#ff536b;color:#fff;font-weight:800;box-shadow:0 0 18px #f52b4b45}
.iconbtn:hover,.send:hover,.action:hover{border-color:#ff6378;box-shadow:0 0 18px #ff304c35}
.metric{border-bottom-color:#3c1d27}.event i{background:#ff405b}
.mark{border-color:#6b2635;box-shadow:0 0 16px #ff304c25}
@keyframes emberShift{0%,100%{background-position:0% 50%}50%{background-position:100% 50%}}
@keyframes redPulse{0%,100%{opacity:1;filter:drop-shadow(0 0 2px #ff405b)}50%{opacity:.72;filter:drop-shadow(0 0 9px #ff405b)}}
@media(prefers-reduced-motion:reduce){body,.hero,.hero:after,.dot{animation:none!important}}


/* Lightweight Jarvis voice-first refresh: GPU-friendly transforms and opacity only. */
:root{--bg:#08070a;--panel:#130b10;--panel2:#1c0d14;--line:#48202b;--ink:#fff1f4;--muted:#b9a5ac;--mint:#ff405b;--mint2:#ffd3da}
body{background:#08070a;background-image:radial-gradient(ellipse at 50% -18%,#5a102588,transparent 58%),linear-gradient(145deg,#08070a,#12090e 55%,#08070a);background-size:100% 100%;animation:none}
.shell{max-width:1120px;padding-top:22px}.top{margin-bottom:18px}.hero{background:linear-gradient(130deg,#2b0d18,#160a10 62%,#210b14);border-color:#612336;box-shadow:0 14px 36px #0007;animation:rise .35s ease both}.hero:after{width:170px;height:170px;right:-75px;top:-100px;box-shadow:0 0 0 20px #ff536a0b,0 0 0 42px #ff536a07;animation:orbBreath 5s ease-in-out infinite}.hero h2{font-size:clamp(28px,5vw,42px);letter-spacing:-1.3px}.hero p{max-width:620px}.grid{gap:16px;margin-top:16px}.panel{border-radius:19px;background:linear-gradient(150deg,#1a0e14,#10090d);border-color:#48202b;box-shadow:0 8px 24px #0004;animation:rise .35s ease both}.chat{scrollbar-width:thin;scrollbar-color:#672638 transparent}.bubble{line-height:1.5}.composer{border-radius:16px;border-color:#63283a;background:#0e080c}.iconbtn{min-height:44px;min-width:46px}.send{min-height:44px;padding-inline:18px}.quick button,.action{transition:transform .18s ease,border-color .18s ease,background-color .18s ease,box-shadow .18s ease}.quick button:active,.action:active,.send:active,.iconbtn:active{transform:scale(.97)}
.voice-stage{display:flex;align-items:center;gap:18px;margin-top:22px;padding:14px 16px;border:1px solid #612336;border-radius:18px;background:linear-gradient(110deg,#1b0a11cc,#10090dcc);max-width:540px;min-height:112px;position:relative;overflow:hidden}.voice-orb{position:relative;width:78px;height:78px;flex:0 0 78px;display:grid;place-items:center}.orb-core{width:42px;height:42px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#ffb3c0,#ff405b 42%,#8d102d 100%);box-shadow:0 0 18px #ff405b88,0 0 42px #ff405b33;z-index:2;transition:transform .25s ease}.orb-ring{position:absolute;inset:6px;border:1px solid #ff536a77;border-radius:50%;opacity:.65}.ring-one{animation:orbRing 3.2s ease-out infinite}.ring-two{inset:0;animation:orbRing 3.2s ease-out 1.6s infinite}.voice-copy{display:flex;flex-direction:column;gap:4px;min-width:0}.voice-copy strong{font-size:11px;letter-spacing:1.7px;color:#ff9cac}.voice-copy span{font-size:12px;color:#b9a5ac;line-height:1.4}.voice-wave{height:22px;display:flex;align-items:center;gap:4px;margin-top:5px}.voice-wave i{display:block;width:3px;height:5px;border-radius:5px;background:#ff526d;opacity:.55;transform:scaleY(.65);transition:transform .2s ease;animation:waveIdle 1.8s ease-in-out infinite}.voice-wave i:nth-child(2n){animation-delay:.2s}.voice-wave i:nth-child(3n){animation-delay:.45s}.voice-wave i:nth-child(4n){animation-delay:.65s}.voice-live .orb-core{transform:scale(1.12);box-shadow:0 0 24px #ff4055,0 0 55px #ff405566}.voice-live .ring-one{animation-duration:1.7s}.voice-live .ring-two{animation-duration:1.7s}.voice-live .voice-wave i{opacity:1;animation-name:waveLive;animation-duration:.75s}.voice-live #voiceStageTitle{color:#ff637b}.voice-live #voiceStageHint{color:#ffe0e5}
@keyframes orbRing{0%{transform:scale(.75);opacity:.75}100%{transform:scale(1.35);opacity:0}}@keyframes orbBreath{0%,100%{opacity:.55}50%{opacity:1}}@keyframes waveIdle{0%,100%{transform:scaleY(.5)}50%{transform:scaleY(1.1)}}@keyframes waveLive{0%,100%{transform:scaleY(.35)}50%{transform:scaleY(2.5)}}
@media(max-width:760px){.shell{padding:12px 10px 24px}.top{gap:8px;align-items:flex-start}.brand{gap:9px}.mark{width:36px;height:36px;flex-basis:36px}.top .status{align-self:center}.hero{padding:19px 17px;border-radius:20px}.voice-stage{margin-top:17px;padding:11px 12px;gap:12px;min-height:98px}.voice-orb{width:66px;height:66px;flex-basis:66px}.orb-core{width:36px;height:36px}.grid{grid-template-columns:1fr;gap:12px}.panel{padding:14px;border-radius:17px}.chat{min-height:210px;max-height:360px}.reference-panel{padding:10px!important}.footer{padding-inline:10px}}
@media(prefers-reduced-motion:reduce){.voice-stage *,.hero:after{animation:none!important;transition:none!important}}


/* Fast mobile controls + speech-only floating orb */
html{scroll-behavior:auto}body{background-size:100% 100%;animation:none!important}
.hero,.panel{animation:none!important;box-shadow:0 8px 24px #0004}.hero:after{animation:none!important}
button{touch-action:manipulation;-webkit-tap-highlight-color:transparent}
.iconbtn,.send,.action,.quick button,.voice-btn{min-height:44px;border-radius:13px;font-weight:750;letter-spacing:.1px;transition:background-color .14s ease,border-color .14s ease,transform .12s ease,filter .14s ease}
.iconbtn:active,.send:active,.action:active,.quick button:active,.voice-btn:active{transform:scale(.97)}
.voice-btn{display:inline-flex;align-items:center;justify-content:center;gap:9px;min-width:142px;padding:10px 15px;border:1px solid #ff536d;background:linear-gradient(120deg,#ff405b,#b91437);color:#fff;font-size:13px;box-shadow:0 5px 16px #f52b4b26}
.voice-btn .mic-glyph{font-size:17px;line-height:1}.voice-btn[aria-pressed="true"]{background:#2a111a;border-color:#ff536d;color:#ffb8c3;box-shadow:inset 0 0 0 1px #ff536d44}
.send{min-width:72px;background:#ff405b;border-color:#ff405b;color:white;box-shadow:none}
.iconbtn,.action,.quick button{background:#211017;border-color:#512331;color:#ffd3da}.quick button{padding:9px 13px;font-size:12px}
.composer{gap:9px;padding:7px;border-radius:15px}.composer input{font-size:16px;padding:10px 7px}
.voice-stage{display:none;position:fixed;z-index:40;left:50%;bottom:calc(18px + env(safe-area-inset-bottom));transform:translateX(-50%);width:min(300px,calc(100vw - 28px));min-height:82px;padding:10px 14px;gap:13px;border:1px solid #873046;border-radius:20px;background:rgba(18,8,13,.96);box-shadow:0 12px 36px #000b,0 0 24px #ff405b24;backdrop-filter:blur(10px);pointer-events:none}
.voice-visible .voice-stage{display:flex;animation:orbEnter .18s ease-out both}
.voice-orb{width:58px;height:58px;flex-basis:58px}.orb-core{width:34px;height:34px;box-shadow:0 0 18px #ff405b88}.orb-ring{inset:5px}.ring-two{inset:0}
.voice-copy strong{font-size:10px;letter-spacing:1.5px}.voice-copy span{font-size:11px}
.voice-wave{height:18px;margin-top:3px}.voice-wave i{animation:none;height:4px}
.voice-visible .voice-wave i{animation:waveLive .65s ease-in-out infinite}
.voice-visible .voice-wave i:nth-child(2n){animation-delay:.12s}.voice-visible .voice-wave i:nth-child(3n){animation-delay:.24s}.voice-visible .voice-wave i:nth-child(4n){animation-delay:.36s}
.voice-visible .orb-core{animation:orbBreath 1.2s ease-in-out infinite}
@keyframes orbEnter{from{opacity:0;transform:translate(-50%,8px) scale(.96)}to{opacity:1;transform:translate(-50%,0) scale(1)}}
@media(max-width:760px){.shell{padding:12px 10px 25px}.top{gap:7px}.top a{min-height:40px!important;padding:8px 9px!important;font-size:11px!important}.hero{padding:17px 15px}.grid{gap:10px}.panel{padding:13px}.chat{min-height:190px;max-height:340px}.composer{position:sticky;bottom:8px;z-index:5;box-shadow:0 4px 18px #0008}.voice-btn{min-width:112px;padding:9px 11px}.voice-btn .mic-label{font-size:12px}.quick{gap:6px}.quick button{padding:8px 10px}}
@media(prefers-reduced-motion:reduce){.voice-stage,.voice-stage *{animation:none!important;transition:none!important}}


/* Voice-first Jarvis: centered interactive orb, hidden-on-demand chat, lightweight controls */
.chat-toggle{min-height:42px;padding:8px 14px;border:1px solid #873046;border-radius:13px;background:linear-gradient(120deg,#35111d,#1b0b12);color:#ffe1e6;font-weight:800;touch-action:manipulation}
.voice-stage{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:13px;width:100%;min-height:280px;margin:16px auto 10px;padding:18px 12px;border:1px solid #542131;border-radius:24px;background:radial-gradient(circle at 50% 48%,#42101f88,transparent 52%),linear-gradient(145deg,#1a0c12,#0d080c);box-shadow:0 12px 32px #0005;position:relative;overflow:hidden;pointer-events:auto;z-index:2}
.voice-orb-button{position:relative;z-index:3;display:grid;place-items:center;width:176px;height:176px;padding:0;border:0;border-radius:50%;background:transparent;cursor:pointer;touch-action:manipulation;-webkit-tap-highlight-color:transparent;isolation:isolate;pointer-events:auto}
.voice-orb-button:focus-visible{outline:2px solid #ff91a4;outline-offset:7px}
.voice-orb-button .orb-ring{position:absolute;inset:7px;border:1px solid #ff536a88;border-radius:50%;pointer-events:none}
.voice-orb-button .ring-one{animation:orbRing 3.2s ease-out infinite}.voice-orb-button .ring-two{inset:0;animation:orbRing 3.2s ease-out 1.6s infinite}
.voice-orb-button .orb-core{width:118px;height:118px;display:grid;place-items:center;border:1px solid #ff91a455;border-radius:50%;background:radial-gradient(circle at 35% 28%,#ffbdc8,#ff405b 39%,#8c102c 78%,#330b19);box-shadow:0 0 28px #ff405b99,0 0 75px #ff405b36,inset 0 0 22px #fff3;transition:transform .2s ease,box-shadow .2s ease}
.voice-wave{height:34px;display:flex;align-items:center;justify-content:center;gap:4px;margin:0}.voice-wave i{width:4px;height:8px;border-radius:8px;background:#fff0f3;opacity:.78;transform:scaleY(.65);animation:waveIdle 1.7s ease-in-out infinite}.voice-wave i:nth-child(2n){animation-delay:.15s}.voice-wave i:nth-child(3n){animation-delay:.3s}.voice-wave i:nth-child(4n){animation-delay:.45s}
.voice-style-control{display:flex;align-items:center;justify-content:center;gap:8px;flex-wrap:wrap;width:100%;font-size:10px;color:#d9aab5}.voice-style-control label{font-weight:800;letter-spacing:1px;color:#ff9cac}.voice-style-control select{max-width:190px;background:#1b1016;color:#fff1f4;border:1px solid #873046;border-radius:10px;padding:7px 10px;font-size:11px;font-weight:750}.voice-style-control span{font-size:10px;color:#aa929a}.voice-copy{text-align:center;display:flex;flex-direction:column;align-items:center;gap:4px}.voice-copy strong{font-size:11px;letter-spacing:2px;color:#ff9cac}.voice-copy span{font-size:12px;color:#b9a5ac}
.voice-live .voice-orb-button .orb-core{transform:scale(1.06);box-shadow:0 0 35px #ff4055,0 0 90px #ff405566,inset 0 0 22px #fff4}.voice-live .voice-orb-button .ring-one,.voice-live .voice-orb-button .ring-two{animation-duration:1.6s}.voice-live .voice-orb-button .voice-wave i{animation-name:waveLive;animation-duration:.65s;opacity:1}.voice-speaking .voice-copy strong{color:#ff657d}.voice-speaking .voice-orb-button .orb-core{box-shadow:0 0 40px #ff4055,0 0 100px #ff405588,inset 0 0 22px #fff5}
.assistant-panel{display:none}.chat-open .assistant-panel{display:block;animation:chatReveal .2s ease both}.chat-open .grid{margin-top:10px}@keyframes chatReveal{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
.chat-open .hero,.chat-open #voiceStage,.chat-open .side-stack,.chat-open .footer{display:none!important}.chat-open .shell{max-width:900px;min-height:100dvh;padding-top:12px}.chat-open .grid{display:block;margin:0}.chat-open .assistant-panel{display:flex;flex-direction:column;min-height:calc(100dvh - 88px);border-radius:20px}.chat-open .assistant-panel h3{font-size:18px;padding-bottom:10px;border-bottom:1px solid #48202b}.chat-open .chat{flex:1;min-height:45vh;max-height:none}.chat-open .composer{position:sticky;bottom:0;background:#10090d;z-index:4}.chat-open .reference-panel,.chat-open #contentTools,.chat-open .permission{display:none!important}.chat-open .top{position:sticky;top:0;z-index:8;padding:7px 0;background:#09070af2;backdrop-filter:blur(8px)}
.quick button:disabled,.action:disabled{opacity:.55;transform:none;filter:saturate(.6)}.quick button{min-height:44px;padding:9px 13px;font-weight:750}
@media(max-width:760px){.top{align-items:center;flex-wrap:wrap}.top>div:first-child{flex:1}.top .status{order:4;width:100%;justify-content:center}.chat-toggle{font-size:12px;padding:8px 12px}.voice-stage{min-height:250px;margin:12px auto 8px;border-radius:20px}.voice-orb-button{width:160px;height:160px}.voice-orb-button .orb-core{width:108px;height:108px}.grid{grid-template-columns:1fr}.assistant-panel{padding:13px}.chat{min-height:180px;max-height:42vh}.composer{position:static}.quick{gap:7px}.quick button{flex:1 1 calc(50% - 7px);font-size:11px}}
@media(prefers-reduced-motion:reduce){.voice-stage *,.assistant-panel{animation:none!important;transition:none!important}}
.embedded-page{display:none;min-height:calc(100dvh - 105px);border:1px solid #612336;border-radius:18px;overflow:hidden;background:#09070a}.embedded-toolbar{height:46px;display:flex;align-items:center;justify-content:space-between;padding:6px 12px;background:#170b11;border-bottom:1px solid #48202b}.embedded-toolbar strong{font-size:12px;letter-spacing:1px;color:#ffb5c0}.embedded-toolbar button{border:1px solid #873046;border-radius:10px;background:#29111b;color:#ffe1e6;padding:7px 11px;font-weight:750}.embedded-page iframe{display:block;width:100%;height:calc(100dvh - 153px);min-height:560px;border:0;background:#09070a}.embedded-open #embeddedPage{display:block}.embedded-open .hero,.embedded-open .grid,.embedded-open .footer{display:none!important}.embedded-open .shell{max-width:1100px}.embedded-open .voice-stage{position:fixed;z-index:50;left:50%;bottom:10px;transform:translateX(-50%);width:138px;min-height:96px;padding:6px;border-radius:18px;background:rgba(18,8,13,.96);box-shadow:0 10px 30px #000b;pointer-events:auto}.embedded-open .voice-style-control{display:none}.embedded-open .voice-orb-button{width:66px;height:66px}.embedded-open .voice-orb-button .orb-core{width:44px;height:44px}.embedded-open .voice-copy strong{font-size:9px}.embedded-open .voice-copy span{display:none}.embedded-open .voice-wave{height:20px}@media(max-width:760px){.embedded-page iframe{height:calc(100dvh - 153px);min-height:500px}.embedded-open .shell{padding:8px}.embedded-open .top{margin-bottom:8px}}
</style></head>
<body><div class="shell">
<header class="top"><div class="brand"><div class="mark"><img src="https://mokivo-space.github.io/Mokivo-space1/img/logo.webp" alt="Mokivo logo"></div><div><h1>Mokivo</h1><p>Personal Instagram operations assistant</p></div></div><div style="display:flex;gap:7px;flex-wrap:wrap;justify-content:flex-end"><a href="/instagram/accounts/manage" style="display:inline-flex;align-items:center;justify-content:center;padding:9px 12px;border:1px solid #7b293b;border-radius:11px;color:#ff8295;text-decoration:none;font-weight:750;font-size:12px;background:#1b1016">Instagram accounts</a><a href="/security" style="display:inline-flex;align-items:center;justify-content:center;padding:9px 12px;border:1px solid #8d2941;border-radius:11px;color:#ff8295;text-decoration:none;font-weight:750;font-size:12px;background:#1b1016">Security</a><a href="/dev-lab" style="display:inline-flex;align-items:center;justify-content:center;padding:9px 12px;border:1px solid #8d2941;border-radius:11px;color:#ff8295;text-decoration:none;font-weight:750;font-size:12px;background:#1b1016">Dev Lab</a><a href="/comments" style="display:inline-flex;align-items:center;justify-content:center;padding:9px 12px;border:1px solid #8d2941;border-radius:11px;color:#ffb5c0;text-decoration:none;font-weight:750;font-size:12px;background:#1b1016">Comments</a></div><button class="chat-toggle" id="chatToggle" type="button" aria-expanded="false">☰ Chat</button><div class="status" id="systemStatus"><i class="dot"></i><span>Connecting</span></div></header>
<section id="embeddedPage" class="embedded-page" aria-label="Mokivo section"><div class="embedded-toolbar"><strong id="embeddedTitle">Comments</strong><button id="embeddedBack" type="button">← Back to Jarvis</button></div><iframe id="embeddedFrame" title="Mokivo section" loading="lazy" allow="microphone; autoplay"></iframe></section>
<section class="hero"><div class="eyebrow">YOUR CONTROL CENTER</div><h2>Talk to Jarvis.</h2><p>Natural voice. Clear answers. Your Instagram operations, one conversation away.</p></section>
<div class="voice-stage" id="voiceStage"><div class="voice-style-control"><label for="jarvisVoiceChoice">JARVIS VOICE</label><select id="jarvisVoiceChoice" aria-label="Choose Jarvis voice"><option value="male">Indian Gen-Z guy</option><option value="female">Indian Gen-Z girl</option></select><span id="voiceStyleHint">Puck · upbeat · changes next session</span></div><button class="voice-orb-button" id="voiceOrbButton" type="button" aria-label="Start Jarvis voice" aria-pressed="false"><span class="orb-ring ring-one"></span><span class="orb-ring ring-two"></span><span class="orb-core"><span class="voice-wave" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i><i></i></span></span></button><div class="voice-copy"><strong id="voiceStageTitle">JARVIS READY</strong><span id="voiceStageHint">Tap the circle to start talking</span></div></div>
<div class="grid">
<section class="panel assistant-panel" id="assistantPanel"><h3>Jarvis assistant</h3><div class="chat" id="chat" aria-live="polite"><div class="bubble jarvis"><small>JARVIS</small>I'm here. Talk normally — ask questions, think out loud, brainstorm, or tell me what you want done. You don't need exact commands.</div></div>
<form class="composer" id="commandForm"><input id="command" autocomplete="off" placeholder="Tell Jarvis what you need…" maxlength="700"><button class="send" id="send" type="submit">Send</button></form>
<div class="quick"><button data-command="Make me a Reel script using what has performed best">Make a script</button><button data-command="Analyse my latest Reel performance and learn">Analyse my Reels</button><button data-command="Show my automation status">System status</button><button data-command="Enable comment monitoring">Comment monitoring</button></div>
<section class="reference-panel" style="margin-top:13px;padding:12px;border:1px solid #48202b;border-radius:15px;background:#151d19">
<strong style="display:block;font-size:12px;margin-bottom:5px">Video references (optional, recommended)</strong>
<p class="muted" style="margin:0 0 9px">Show Jarvis the look you want before creating a script: style, layout, colours, typography, character, mood or motion. Up to 4 images, 5 MB each.</p>
<div class="actionrow"><button class="action" id="liveWatchButton" type="button">◉ Start Live Watch</button><label class="action" for="referenceFiles">＋ Add reference images</label><input id="referenceFiles" type="file" accept="image/png,image/jpeg,image/webp" multiple style="display:none"><label class="action" for="referenceVideo">＋ Add a Reel / video</label><input id="referenceVideo" type="file" accept="video/mp4,video/webm,video/quicktime" style="display:none"><button class="action" id="clearReferences" type="button">Clear references</button></div>
<p class="muted" style="margin:8px 0 0">Live Watch on Android uses the companion app: install it, enter your Mokivo dashboard login, tap Start screen sharing and approve Android's prompt. Then switch to Instagram and scroll Reels; return here and ask Jarvis to analyse or save the style. Up to 8 visual frames are sampled; spoken audio is not transcribed. <a href="https://github.com/Mokivo-Space/Insta-bot/actions/runs/52345586252" target="_blank" rel="noopener">Download Android Live Watch APK</a>.</p>
<video id="referenceVideoPreview" controls playsinline style="display:none;width:min(100%,220px);margin-top:9px;border-radius:12px"></video>
<div id="referenceVideoStatus" class="muted" style="margin-top:6px"></div>
<div class="actionrow" style="margin-top:8px"><input id="reelSourceUrl" type="url" placeholder="Original Reel link (optional)" style="flex:1;min-width:180px;background:#10090d;color:#fff1f4;border:1px solid #552638;border-radius:10px;padding:9px"><input id="reelLearningNote" type="text" maxlength="300" placeholder="Your note (optional)" style="flex:1;min-width:150px;background:#10090d;color:#fff1f4;border:1px solid #552638;border-radius:10px;padding:9px"><button class="action" id="saveReelLearning" type="button" disabled>Save this Reel's style to AI</button></div>
<div id="referencePreview" class="actionrow" style="margin-top:9px"></div>
</section>
<div class="quick" id="contentTools" style="display:none;flex-wrap:wrap">
<button class="action" id="renderBtn" title="Create an animated vertical graphic Reel from the Claude scene plan.">Render animated Reel</button>
<button class="action" id="voiceoverBtn" title="Generate a natural voiceover from the latest script using ElevenLabs.">Make ElevenLabs voiceover</button>
<select id="voiceChoice" aria-label="ElevenLabs voice" style="max-width:180px;background:#1b1016;color:#fff1f4;border:1px solid #48202b;border-radius:10px;padding:9px"><option value="">Choose voice</option></select>
<video id="videoPreview" controls playsinline style="display:none;width:min(100%,300px);border-radius:14px;background:#080b09"></video>
<audio id="voicePreview" controls style="display:none;max-width:100%"></audio>
<a id="videoDownload" class="action" style="display:none">Download Reel</a><a id="coverDownload" class="action" style="display:none" download="mokivo-reel-cover.png">Download Cover</a>
</div>
<div class="permission">Sensitive actions — such as enabling automatic public replies, sending messages or pausing automation — require a separate confirmation. Microphone access is controlled by Android/browser permissions.</div></section>
<aside class="side-stack">
<section class="panel"><h3>Learning engine</h3><div class="metric"><span>Reels in memory</span><strong id="reelCount">—</strong></div><div class="metric"><span>Tracked competitor profiles</span><strong id="competitorCount">—</strong></div><div class="metric"><span>Background learning</span><strong id="learningState">Checking…</strong></div><div class="metric"><span>Last learning run</span><strong id="lastRun">—</strong></div><p class="muted">Uses available account insights and public signals from profiles you track. Caption hooks can be analysed; spoken hooks need transcript access.</p><div class="actionrow"><button class="action" id="learnNow" title="Sync your Reels and tracked public competitor signals now.">Learn now</button><button class="action" id="refresh" title="Refresh system status without changing settings.">Refresh status</button></div></section>
<section class="panel"><h3>Saved visual references</h3><div id="liveReferences" class="activity"><div class="muted">No saved references yet.</div></div></section>
<section class="panel"><h3>Reel learning library</h3><p class="muted">Saved hooks, pacing, editing patterns, captions and CTAs are reused as inspiration when Jarvis creates future Reels.</p><div id="reelLibrary" class="activity"><div class="muted">No learned Reels saved yet.</div></div></section>
<section class="panel"><h3>Automation & permissions</h3><div class="metric"><span>Comment review</span><strong id="commentState">—</strong></div><div class="metric"><span>Automatic replies</span><strong id="replyState">—</strong></div><div class="metric"><span>Jarvis background checks</span><strong id="automationState">—</strong></div><div class="metric"><span>Main DM automation</span><strong id="dmBotState">—</strong></div><div class="metric"><span>Public replies</span><strong id="publicState">—</strong></div><div class="actionrow"><button class="action" data-command="Enable comment monitoring">Enable comment monitoring</button><button class="action" data-command="Enable automatic replies">Enable auto replies</button><button class="action" data-command="Pause automation">Pause automation</button><button class="action" data-command="Resume automation">Resume automation</button></div></section>
<section class="panel"><h3>Comment approvals</h3><div id="approvals" class="activity"><div class="muted">No pending approvals.</div></div></section><section class="panel"><h3>Recent activity</h3><div class="activity" id="activity"><div class="event wait"><i></i><span>Waiting for the first status check.</span></div></div></section>
</aside></div><div class="footer">Mokivo runs only with the permissions and API access you grant. No hidden Instagram access.</div>
</div>
<script>
(()=>{const $=id=>document.getElementById(id),chat=$('chat'),input=$('command');let busy=false,recognition=null,listening=false,seenEvents=new Set(),conversation=[];
function bubble(text,who='jarvis'){const el=document.createElement('div');el.className='bubble '+who;const label=document.createElement('small');label.textContent=who==='user'?'YOU':'JARVIS';el.append(label,document.createTextNode(text));chat.append(el);chat.scrollTop=chat.scrollHeight;return el}
function setChatOpen(open,updateUrl=true){const isOpen=!!open;document.body.classList.toggle('chat-open',isOpen);$('chatToggle').setAttribute('aria-expanded',String(isOpen));$('chatToggle').textContent=isOpen?'✕ Close chat':'☰ Chat';const target=isOpen?'/jarvis/chat':'/jarvis';if(updateUrl&&location.pathname!==target)history.pushState({jarvisChat:isOpen},'',target);if(isOpen){setTimeout(()=>{chat.scrollTop=chat.scrollHeight;input.focus({preventScroll:true})},80)}}
function openEmbeddedPage(path,updateUrl=true){const frame=$('embeddedFrame');document.body.classList.remove('chat-open');document.body.classList.add('embedded-open');const pageTitles={'/comments':'Comment control center','/automation':'DM & automation controls','/ai-studio':'AI Studio','/competitor-intel':'Competitor intelligence','/instagram/accounts/manage':'Instagram accounts','/security':'Security center','/dev-lab':'Developer lab'};$('embeddedTitle').textContent=pageTitles[path]||'Mokivo';$('chatToggle').style.display='none';if(frame.dataset.path!==path){frame.dataset.path=path;frame.src=path;}if(listening){document.body.classList.add('voice-live');if(audioContext&&audioContext.state!=='running')audioContext.resume().catch(()=>{});if(liveSocket&&liveSocket.readyState===WebSocket.OPEN&&liveSetupReady){$('voiceStageTitle').textContent='JARVIS LISTENING';$('voiceStageHint').textContent='Still listening — talk anytime';}}if(updateUrl&&location.pathname!==path)history.pushState({mokivoPage:path},'',path)}
function closeEmbeddedPage(updateUrl=true){document.body.classList.remove('embedded-open');$('chatToggle').style.display='';const frame=$('embeddedFrame');if(frame.dataset.path){frame.src='about:blank';delete frame.dataset.path;}if(updateUrl&&location.pathname!=='/jarvis')history.pushState({jarvisHome:true},'','/jarvis')}
$('embeddedBack').addEventListener('click',()=>closeEmbeddedPage());
document.querySelectorAll('a[href="/comments"]').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();openEmbeddedPage('/comments')}));
$('chatToggle').addEventListener('click',()=>setChatOpen(!document.body.classList.contains('chat-open')));
$('voiceOrbButton').addEventListener('click',e=>{e.preventDefault();e.stopPropagation();if(voiceTicketBusy)return;if(listening){stopGeminiVoice();return;}startGeminiVoice();});
window.addEventListener('popstate',()=>{const path=location.pathname.replace(/\/+$/,'')||'/';if(path==='/comments')openEmbeddedPage('/comments',false);else{closeEmbeddedPage(false);setChatOpen(path.endsWith('/jarvis/chat'),false)}});
if(location.pathname.replace(/\/+$/,'')==='/comments')openEmbeddedPage('/comments',false);else if(location.pathname.replace(/\/+$/,'').endsWith('/jarvis/chat'))setChatOpen(true,false);
function speak(text){/* Gemini Live supplies native speech; browser TTS intentionally disabled. */}
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:body?{'Content-Type':'application/json'}:{},body:body?JSON.stringify(body):undefined,cache:'no-store'});let data={};try{data=await r.json()}catch(e){}if(!r.ok)throw new Error(data.detail||'Request failed');return data}
function renderApprovals(items){const root=$('approvals');root.innerHTML='';if(!items.length){root.textContent='No pending approvals.';return;}items.forEach(item=>{const card=document.createElement('div');card.className='event wait';card.style.display='block';card.style.padding='10px 0';const who=document.createElement('strong');who.textContent='@'+(item.username||'unknown');const comment=document.createElement('div');comment.className='muted';comment.style.margin='4px 0';comment.textContent=item.comment_text||'';const reason=document.createElement('div');reason.className='muted';reason.textContent=item.reason||'Needs review';const reply=document.createElement('div');reply.style.margin='7px 0';reply.textContent='Suggested reply: '+(item.suggested_reply||'No draft');const actions=document.createElement('div');actions.className='actionrow';const approve=document.createElement('button');approve.className='action';approve.textContent='Approve & send';approve.disabled=!item.suggested_reply;approve.addEventListener('click',async()=>{if(!confirm('This will publish the suggested public reply to Instagram. Send it?'))return;approve.disabled=true;try{const result=await api('/api/comments/approvals/'+item.id+'/resolve',{decision:'approve'});addEvent(result.message||'Reply sent.');await refresh();}catch(e){addEvent(e.message,'error');approve.disabled=false;}});const reject=document.createElement('button');reject.className='action';reject.textContent='Reject';reject.addEventListener('click',async()=>{try{await api('/api/comments/approvals/'+item.id+'/resolve',{decision:'reject'});addEvent('Comment approval rejected.');await refresh();}catch(e){addEvent(e.message,'error');}});const remove=document.createElement('button');remove.className='action';remove.textContent='Delete from Instagram';remove.addEventListener('click',async()=>{if(!confirm('Permanently delete this comment from Instagram? This cannot be undone.'))return;remove.disabled=true;try{const response=await fetch('/api/comments/approvals/'+encodeURIComponent(item.id),{method:'DELETE',cache:'no-store'});let data={};try{data=await response.json()}catch(e){}if(!response.ok)throw new Error(data.detail||'Instagram rejected deletion ('+response.status+').');addEvent(data.message||'Instagram confirmed deletion.');remove.textContent='Deleted';remove.disabled=true;try{await refresh();}catch(refreshError){addEvent('Comment was deleted, but the list could not refresh: '+refreshError.message,'wait');}}catch(e){addEvent(e.message,'error');remove.disabled=false;}});actions.append(approve,reject,remove);card.append(who,comment,reason,reply,actions);root.append(card);});}
async function refreshLiveReferences(){const root=$('liveReferences');if(!root)return;try{const d=await api('/api/jarvis/live-references');root.innerHTML='';const items=d.references||[];if(!items.length){root.textContent='No saved visual references yet. Save selected images or Reel frames from AI Studio to keep them here.';return;}items.forEach(item=>{const card=document.createElement('div');card.className='event';card.style.display='block';card.style.padding='9px 0';const title=document.createElement('strong');title.textContent=item.description||'Saved Reel reference';const note=document.createElement('div');note.className='muted';note.textContent=item.user_note||'';const date=document.createElement('div');date.className='muted';date.textContent=item.created_at||'';const remove=document.createElement('button');remove.className='action';remove.textContent='Delete';remove.addEventListener('click',async()=>{if(!confirm('Delete this saved visual reference?'))return;try{const r=await fetch('/api/jarvis/live-references/'+encodeURIComponent(item.id),{method:'DELETE',cache:'no-store'});if(!r.ok)throw new Error('Could not delete this reference.');addEvent('Saved visual reference deleted.');await refreshLiveReferences();}catch(e){addEvent(e.message,'error');}});const actions=document.createElement('div');actions.className='actionrow';actions.append(remove);card.append(title,note,date,actions);root.append(card);});}catch(e){root.textContent='Could not load saved references: '+e.message;}}
function addEvent(text,type=''){const el=document.createElement('div');el.className='event '+type;const dot=document.createElement('i'),span=document.createElement('span');span.textContent=text;el.append(dot,span);$('activity').prepend(el);while($('activity').children.length>5)$('activity').lastChild.remove()}
async function refresh(){try{const d=await api('/api/jarvis/status');$('systemStatus').innerHTML='<i class="dot"></i><span>System ready</span>';$('reelCount').textContent=d.reels??'—';$('competitorCount').textContent=d.competitors??'—';$('learningState').textContent=d.learning_enabled?'Scheduled':'Paused';$('lastRun').textContent=d.last_run||'Not yet';$('commentState').textContent=d.comments_enabled?'On':'Off';$('replyState').textContent=d.auto_replies_enabled?'On':'Off';$('automationState').textContent=d.automation_enabled?'On':'Off';$('dmBotState').textContent=d.bot_paused?'Paused':'On';$('publicState').textContent=d.public_replies?'On':'Off';renderApprovals(d.approvals||[]);await refreshLiveReferences();await refreshReelLibrary();(d.events||[]).forEach(x=>{const key=x.status+'|'+x.summary;if(!seenEvents.has(key)){seenEvents.add(key);addEvent(x.summary,x.status==='error'?'error':'');}});return true;}catch(e){$('systemStatus').innerHTML='<span>Connection issue</span>';addEvent(e.message,'error');return false}}
async function runCommand(raw){const text=raw.trim();if(!text||busy)return;busy=true;$('send').disabled=true;$('systemStatus').classList.add('busy');bubble(text,'user');input.value='';let answer='';const history=conversation.slice(-8);conversation.push({role:'user',text});
let generatedProjectId=null;
try{
 const plan=await api('/api/jarvis/agent',{text,history});
 if(plan.content_project_id){generatedProjectId=plan.content_project_id;lastContentProjectId=generatedProjectId;$('contentTools').style.display='flex';}
 if(plan.confirmation_required){
   if(confirm(plan.confirmation_text||'Jarvis wants to make this change. Continue?')){
     const done=await api('/api/jarvis/agent/confirm',{ticket:plan.ticket,reference_images:selectedReferenceImages,reference_video_frames:selectedReferenceVideoFrames,reference_video_meta:referenceVideoMeta});
     answer=done.reply||'The requested change was applied.';
     if(done.content_project_id){lastContentProjectId=done.content_project_id;$('contentTools').style.display='flex';loadElevenVoices();}
     addEvent(answer);
   }else answer='Cancelled. Nothing was changed.';
 }else answer=plan.reply||'I am listening. Tell me a little more about what you want.';
 bubble(answer);conversation.push({role:'assistant',text:answer});if(conversation.length>12)conversation=conversation.slice(-12);
 await refresh();
}catch(e){answer='I could not complete that: '+e.message;bubble(answer);addEvent(answer,'error');}
finally{busy=false;$('send').disabled=false;$('systemStatus').classList.remove('busy');input.focus();}
}
$('commandForm').addEventListener('submit',e=>{e.preventDefault();runCommand(input.value)});
async function runLearning(){
 const buttons=[...document.querySelectorAll('[data-command]')].filter(b=>(b.dataset.command||'').toLowerCase().startsWith('analyse my latest reel performance'));
 const learn=$('learnNow');
 const originals=buttons.map(b=>b.textContent);
 buttons.forEach(b=>{b.disabled=true;b.textContent='Analysing…'});
 learn.disabled=true;learn.textContent='Learning…';
 try{
  const result=await api('/api/automation/run',{});
  addEvent(result.message||'Learning cycle completed.');
  await refresh();
 }catch(e){addEvent('Learning failed: '+e.message,'error')}
 finally{
  buttons.forEach((b,i)=>{b.disabled=false;b.textContent=originals[i]});
  learn.disabled=false;learn.textContent='Learn now';
 }
}
async function runQuickCommand(command,button){
 const value=(command||'').trim().toLowerCase();
 if(value.startsWith('analyse my latest reel performance')){await runLearning();return;}
 if(value==='show my automation status'){const ok=await refresh();if(ok)addEvent('System status refreshed.');return;}
 if(busy){addEvent('Jarvis is handling the previous request. Try again in a moment.','wait');return;}
 const original=button?.textContent||'';
 if(button)button.disabled=true;
 try{
  if(value==='enable comment monitoring'){
   await api('/api/comments/settings',{comments_enabled:true});
   addEvent('Comment monitoring enabled. New comments will be reviewed and risky ones held for approval.');
  }else if(value==='enable automatic replies'){
   if(!confirm('Enable AI-reviewed automatic public replies? Risky or uncertain comments will still be held for your approval.'))return;
   await api('/api/comments/settings',{comments_enabled:true,auto_replies_enabled:true});
   addEvent('AI-reviewed automatic replies enabled. Risky comments remain approval-gated.');
  }else if(value==='pause automation'){
   await api('/api/jarvis/settings',{bot_paused:true,automation_enabled:false});
   addEvent('Automation paused. No new scheduled learning cycle will run.');
  }else if(value==='resume automation'){
   if(!confirm('Resume scheduled learning and comment automation with your current reply settings?'))return;
   await api('/api/jarvis/settings',{bot_paused:false,automation_enabled:true});
   addEvent('Automation resumed with your saved comment and reply settings.');
  }else{
   await runCommand(command);return;
  }
  await refresh();
 }catch(e){addEvent('Control action failed: '+e.message,'error');}
 finally{if(button){button.disabled=false;button.textContent=original;}}
}
document.querySelectorAll('[data-command]').forEach(b=>b.addEventListener('click',()=>runQuickCommand(b.dataset.command,b)));
$('learnNow').addEventListener('click',runLearning);
$('refresh').addEventListener('click',refresh);
let lastContentProjectId=null,voiceListLoaded=false,lastVideoUrl=null,lastCoverUrl=null,selectedReferenceImages=[],selectedReferenceVideoFrames=[],referenceVideoMeta=null,referenceVideoUrl=null;
async function refreshReelLibrary(){const root=$('reelLibrary');if(!root)return;try{const d=await api('/api/jarvis/reel-library');root.replaceChildren();const items=d.reels||[];if(!items.length){root.textContent='No learned Reels saved yet. Add a video above, then tap Save this Reel’s style to AI.';return;}for(const item of items){const card=document.createElement('div');card.className='event';card.style.cssText='display:block;padding:10px 0;border-bottom:1px solid #3c1d27';const a=item.analysis||{};const title=document.createElement('strong');title.textContent=a.title||item.title||'Learned Reel';const hook=document.createElement('div');hook.className='muted';hook.textContent='Hook: '+(a.hook||'Not identified');const pattern=document.createElement('div');pattern.className='muted';pattern.textContent='Reusable pattern: '+(a.reusable_pattern||'');const meta=document.createElement('div');meta.className='muted';meta.textContent=[a.format,a.pacing,a.editing_style,item.created_at].filter(Boolean).join(' · ');const del=document.createElement('button');del.className='action';del.textContent='Delete';del.addEventListener('click',async()=>{if(!confirm('Delete this learned Reel from AI memory?'))return;try{const response=await fetch('/api/jarvis/reel-library/'+encodeURIComponent(item.id),{method:'DELETE',cache:'no-store'});if(!response.ok){let error={};try{error=await response.json()}catch(e){}throw new Error(error.detail||'Could not delete this learned Reel.');}addEvent('Learned Reel removed from AI memory.');await refreshReelLibrary();}catch(e){addEvent(e.message,'error');}});const actions=document.createElement('div');actions.className='actionrow';actions.append(del);card.append(title,hook,pattern,meta,actions);root.append(card);}}catch(e){root.textContent='Could not load Reel library: '+e.message;}}
$('saveReelLearning').addEventListener('click',async()=>{const btn=$('saveReelLearning');if(!selectedReferenceVideoFrames.length){addEvent('Add a Reel video first so Jarvis can analyse its frames.','wait');return;}btn.disabled=true;btn.textContent='Learning the Reel…';try{const result=await api('/api/jarvis/reel-library',{title:referenceVideoMeta?.name||'Saved Reel',source_url:$('reelSourceUrl').value.trim(),user_note:$('reelLearningNote').value.trim(),duration_seconds:referenceVideoMeta?.duration_seconds||null,frames:selectedReferenceVideoFrames});addEvent('Saved Reel learning: '+(result.analysis?.title||'style and hook patterns added to AI memory.'));await refreshReelLibrary();}catch(e){addEvent('Could not save Reel learning: '+e.message,'error');}finally{btn.disabled=false;btn.textContent='Save this Reel’s style to AI';}});

let liveWatchStream=null,liveWatchVideo=null,liveWatchFrames=[],liveWatchLastSample=0,liveWatchCallback=0,liveWatchAppMode=false,liveWatchPollHandle=null;
async function pollAndroidLiveWatchFrames(){try{const data=await api('/api/jarvis/live-watch/latest');if(data.active&&data.frames?.length){liveWatchFrames=data.frames.slice(-8);selectedReferenceVideoFrames=liveWatchFrames.map((frame,index)=>({...frame,name:'Android Live Watch frame '+(index+1)}));referenceVideoMeta={name:'Android Live Watch Reel capture',duration_seconds:null,frames:selectedReferenceVideoFrames};$('saveReelLearning').disabled=false;$('referenceVideoStatus').textContent='Jarvis is receiving '+selectedReferenceVideoFrames.length+' screen frames from your Android Live Watch companion. Keep scrolling Instagram, then tap Save this Reel’s style to AI.';}else if(liveWatchAppMode&&!liveWatchFrames.length){$('referenceVideoStatus').textContent='Waiting for the Android companion. Open Mokivo Live Watch, enter your dashboard login, tap Start screen sharing, then switch to Instagram.';}}catch(e){$('referenceVideoStatus').textContent='Could not receive Live Watch frames: '+e.message;}}
function startAndroidLiveWatchMode(){liveWatchAppMode=true;liveWatchFrames=[];selectedReferenceVideoFrames=[];referenceVideoMeta=null;$('saveReelLearning').disabled=true;if(liveWatchPollHandle)clearInterval(liveWatchPollHandle);pollAndroidLiveWatchFrames();liveWatchPollHandle=setInterval(pollAndroidLiveWatchFrames,2200);$('liveWatchButton').textContent='■ Stop Live Watch';$('referenceVideoStatus').textContent='Open the Mokivo Live Watch companion app, enter your dashboard login and tap Start screen sharing. Return here after switching to Instagram.';try{const a=document.createElement('a');a.href='mokivo-livewatch://connect?server='+encodeURIComponent(location.origin);a.style.display='none';document.body.appendChild(a);a.click();a.remove();}catch(e){}}
async function stopAndroidLiveWatchMode(){liveWatchAppMode=false;if(liveWatchPollHandle){clearInterval(liveWatchPollHandle);liveWatchPollHandle=null;}try{await api('/api/jarvis/live-watch/stop-current',{});}catch(e){}$('liveWatchButton').textContent='◉ Start Live Watch';$('referenceVideoStatus').textContent='Live Watch stopped.';}
function stopLiveWatch(message='Live Watch stopped.'){if(liveWatchStream){liveWatchStream.getTracks().forEach(track=>track.stop());liveWatchStream=null;}if(liveWatchVideo){liveWatchVideo.pause();liveWatchVideo.srcObject=null;liveWatchVideo.remove();liveWatchVideo=null;}liveWatchCallback=0;const button=$('liveWatchButton');if(button){button.textContent='◉ Start Live Watch';button.disabled=false;}if(message)$('referenceVideoStatus').textContent=message;}
function captureLiveWatchFrame(now){if(!liveWatchStream||!liveWatchVideo)return;if(document.visibilityState==='hidden'&&now-liveWatchLastSample>1250&&liveWatchVideo.videoWidth){try{const canvas=document.createElement('canvas');const scale=Math.min(1,720/(liveWatchVideo.videoWidth||720));canvas.width=Math.round((liveWatchVideo.videoWidth||720)*scale);canvas.height=Math.round((liveWatchVideo.videoHeight||1280)*scale);canvas.getContext('2d').drawImage(liveWatchVideo,0,0,canvas.width,canvas.height);liveWatchFrames.push({name:'Live Watch frame '+(liveWatchFrames.length+1),mime:'image/jpeg',timestamp_seconds:Number((now/1000).toFixed(2)),data:canvas.toDataURL('image/jpeg',0.7)});if(liveWatchFrames.length>8)liveWatchFrames.shift();liveWatchLastSample=now;}catch(err){console.warn('Live Watch frame sample failed',err);}}if(liveWatchVideo&&typeof liveWatchVideo.requestVideoFrameCallback==='function')liveWatchCallback=liveWatchVideo.requestVideoFrameCallback(captureLiveWatchFrame);}
async function startLiveWatch(){const button=$('liveWatchButton');if(liveWatchAppMode){await stopAndroidLiveWatchMode();return;}if(liveWatchStream){stopLiveWatch('Live Watch stopped.');return;}if(/Android/i.test(navigator.userAgent)){startAndroidLiveWatchMode();return;}if(!navigator.mediaDevices?.getDisplayMedia){$('referenceVideoStatus').textContent='Live Watch is not supported in this browser. Install the Mokivo Android companion or upload a Reel video.';return;}button.disabled=true;button.textContent='Requesting screen permission…';try{liveWatchStream=await navigator.mediaDevices.getDisplayMedia({video:{frameRate:{ideal:5,max:8}},audio:false});liveWatchFrames=[];liveWatchLastSample=0;selectedReferenceVideoFrames=[];referenceVideoMeta=null;liveWatchVideo=document.createElement('video');liveWatchVideo.muted=true;liveWatchVideo.playsInline=true;liveWatchVideo.style.cssText='position:fixed;width:2px;height:2px;opacity:.01;left:-10px;top:-10px;pointer-events:none';liveWatchVideo.srcObject=liveWatchStream;document.body.appendChild(liveWatchVideo);await liveWatchVideo.play();button.disabled=false;button.textContent='■ Stop Live Watch';$('referenceVideoStatus').textContent='Live Watch is on. Switch to Instagram and watch the Reel; come back here to save the last captured frames. Keep this browser session open.';const track=liveWatchStream.getVideoTracks()[0];if(track)track.addEventListener('ended',()=>stopLiveWatch('Screen sharing ended.'));if(typeof liveWatchVideo.requestVideoFrameCallback==='function')liveWatchCallback=liveWatchVideo.requestVideoFrameCallback(captureLiveWatchFrame);else{const sampleFallback=()=>{if(!liveWatchStream)return;captureLiveWatchFrame(performance.now());setTimeout(sampleFallback,1200)};sampleFallback();}}catch(err){stopLiveWatch('Live Watch could not start: '+(err.message||'Screen capture permission was not granted.'));} }
$('liveWatchButton').addEventListener('click',startLiveWatch);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible'&&liveWatchStream){if(liveWatchFrames.length){selectedReferenceVideoFrames=liveWatchFrames.slice(-8).map((frame,index)=>({...frame,name:'Live Watch frame '+(index+1)}));referenceVideoMeta={name:'Live Watch Reel capture',duration_seconds:null,sampled_frames:selectedReferenceVideoFrames.map(frame=>frame.timestamp_seconds)};$('saveReelLearning').disabled=false;$('referenceVideoStatus').textContent='Captured '+selectedReferenceVideoFrames.length+' frames while Mokivo was in the background. Save this Reel’s style to AI, or keep watching.';}else $('referenceVideoStatus').textContent='Live Watch is on, but no background frames were captured yet. Keep watching a Reel in Instagram, then return here.';}});
function renderReferencePreviews(){
 const root=$('referencePreview');root.innerHTML='';
 selectedReferenceImages.forEach((ref,index)=>{
  const wrap=document.createElement('div');wrap.style.cssText='position:relative;width:76px;height:76px;border:1px solid #48202b;border-radius:10px;overflow:hidden;background:#1b1016';
  const img=document.createElement('img');img.src=ref.data;img.alt=ref.name;img.style.cssText='width:100%;height:100%;object-fit:cover';
  const remove=document.createElement('button');remove.type='button';remove.textContent='×';remove.title='Remove reference';remove.style.cssText='position:absolute;right:3px;top:3px;border:0;border-radius:50%;background:#111d;color:white;width:22px;height:22px';
  remove.addEventListener('click',()=>{selectedReferenceImages.splice(index,1);renderReferencePreviews()});wrap.append(img,remove);root.append(wrap);
 });
 if(!selectedReferenceImages.length){const note=document.createElement('span');note.className='muted';note.textContent='No reference images selected.';root.append(note);}
}
$('referenceFiles').addEventListener('change',async e=>{
 const files=[...e.target.files||[]];e.target.value='';
 for(const file of files){
  if(selectedReferenceImages.length>=4){addEvent('You can attach up to 4 reference images.','error');break;}
  if(!['image/png','image/jpeg','image/webp'].includes(file.type)){addEvent('Use PNG, JPG or WebP reference images.','error');continue;}
  if(file.size>5*1024*1024){addEvent(file.name+' is over the 5 MB limit.','error');continue;}
  try{const data=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(new Error('Could not read '+file.name));reader.readAsDataURL(file)});selectedReferenceImages.push({name:file.name,mime:file.type,data});}
  catch(err){addEvent(err.message,'error');}
 }
 renderReferencePreviews();
});
$('referenceVideo').addEventListener('change',async e=>{
 const file=e.target.files&&e.target.files[0];e.target.value='';
 if(!file)return;
 if(!['video/mp4','video/webm','video/quicktime'].includes(file.type)){addEvent('Use an MP4, WebM or MOV video.','error');return;}
 if(file.size>100*1024*1024){addEvent('Keep the reference video under 100 MB.','error');return;}
 if(referenceVideoUrl)URL.revokeObjectURL(referenceVideoUrl);
 referenceVideoUrl=URL.createObjectURL(file);
 const preview=$('referenceVideoPreview');preview.src=referenceVideoUrl;preview.style.display='block';
 $('referenceVideoStatus').textContent='Reading the Reel and sampling frames…';
 selectedReferenceVideoFrames=[];referenceVideoMeta=null;
 try{
  const video=document.createElement('video');video.muted=true;video.playsInline=true;video.preload='metadata';video.src=referenceVideoUrl;
  await new Promise((resolve,reject)=>{video.onloadedmetadata=resolve;video.onerror=()=>reject(new Error('Could not read this video. Try another MP4.'))});
  const duration=Math.min(video.duration||0,180);
  if(!duration)throw new Error('This video has no readable duration.');
  const canvas=document.createElement('canvas');const ctx=canvas.getContext('2d');
  const count=Math.min(8,Math.max(3,Math.ceil(duration/3)));
  for(let n=0;n<count;n++){
   const at=count===1?0:Math.min(duration-0.12,(duration*(n+0.5)/count));
   video.currentTime=Math.max(0,at);
   await new Promise((resolve,reject)=>{video.onseeked=resolve;video.onerror=()=>reject(new Error('Could not sample a frame.'))});
   const scale=Math.min(1,720/(video.videoWidth||720));canvas.width=Math.round((video.videoWidth||720)*scale);canvas.height=Math.round((video.videoHeight||1280)*scale);
   ctx.drawImage(video,0,0,canvas.width,canvas.height);
   selectedReferenceVideoFrames.push({name:'Reel frame '+(n+1),mime:'image/jpeg',timestamp_seconds:Number(at.toFixed(2)),data:canvas.toDataURL('image/jpeg',0.72)});
  }
  referenceVideoMeta={name:file.name,duration_seconds:Number(video.duration.toFixed(2)),sampled_frames:selectedReferenceVideoFrames.map(x=>x.timestamp_seconds)};
  $('referenceVideoStatus').textContent='Ready: '+selectedReferenceVideoFrames.length+' sampled frames from '+Math.round(video.duration)+'s Reel. Visual analysis only; spoken audio is not transcribed.';
  $('saveReelLearning').disabled=false;
  renderReferencePreviews();
 }catch(err){selectedReferenceVideoFrames=[];referenceVideoMeta=null;$('referenceVideoStatus').textContent=err.message;addEvent(err.message,'error');}
});
$('clearReferences').addEventListener('click',()=>{selectedReferenceImages=[];selectedReferenceVideoFrames=[];referenceVideoMeta=null;liveWatchFrames=[];if(liveWatchPollHandle){clearInterval(liveWatchPollHandle);liveWatchPollHandle=null;}liveWatchAppMode=false;$('liveWatchButton').textContent='◉ Start Live Watch';$('saveReelLearning').disabled=true;$('referenceVideoStatus').textContent='';$('referenceVideoPreview').style.display='none';if(referenceVideoUrl){URL.revokeObjectURL(referenceVideoUrl);referenceVideoUrl=null;}renderReferencePreviews()});
renderReferencePreviews();
async function loadElevenVoices(){
 const select=$('voiceChoice');select.innerHTML='<option value="">Loading voices…</option>';
 try{const data=await api('/api/jarvis/content/voices');select.innerHTML='<option value="">Choose voice</option>';for(const v of data.voices||[]){const opt=document.createElement('option');opt.value=v.voice_id;opt.textContent=v.name+(v.category?' · '+v.category:'');select.append(opt);}voiceListLoaded=true;if(!data.voices?.length)select.innerHTML='<option value="">No voices available</option>';}
 catch(e){select.innerHTML='<option value="">ElevenLabs unavailable</option>';addEvent(e.message,'error');}
}
async function getContentProject(){if(!lastContentProjectId)throw new Error('Create a script with Jarvis first.');const data=await api('/api/jarvis/content/latest');if(!data.project)throw new Error('No saved script was found.');return data.project;}
async function renderAnimatedReel(){
 const btn=$('renderBtn');if(lastVideoUrl){URL.revokeObjectURL(lastVideoUrl);lastVideoUrl=null;}$('videoPreview').style.display='none';$('videoDownload').style.display='none';btn.disabled=true;btn.textContent='Rendering animation…';
 try{
  const project=await getContentProject(),scenes=Array.isArray(project.scenes)?project.scenes:[];
  if(!scenes.length)throw new Error('This script has no scene plan to animate.');
  const canvas=document.createElement('canvas');canvas.width=720;canvas.height=1280;const ctx=canvas.getContext('2d');
  const palette=project.visual_design?.palette||['#090609','#241018','#fff1f4','#ff8198'];let duration=Math.max(8,Math.min(60,scenes.reduce((n,x)=>n+Math.max(2,Number(x.seconds)||4),0)));let audioDuration=0;
  const fps=30,stream=canvas.captureStream(fps),tracks=[...stream.getVideoTracks()];let audioCtx=null,audioSource=null;
  try{const audioRes=await fetch('/api/jarvis/content/audio/'+encodeURIComponent(lastContentProjectId));if(audioRes.ok){const bytes=await audioRes.arrayBuffer();audioCtx=new AudioContext();await audioCtx.resume();const decoded=await audioCtx.decodeAudioData(bytes);audioDuration=decoded.duration;const dest=audioCtx.createMediaStreamDestination();audioSource=audioCtx.createBufferSource();audioSource.buffer=decoded;audioSource.connect(dest);audioSource.connect(audioCtx.destination);tracks.push(...dest.stream.getAudioTracks());}}
  catch(e){addEvent('No saved voiceover found; rendering visuals without audio.');}
  duration=Math.max(duration,Math.min(60,audioDuration||0));
  const combined=new MediaStream(tracks);const mp4Mime='video/mp4;codecs=avc1.42E01E,mp4a.40.2';const mime=MediaRecorder.isTypeSupported(mp4Mime)?mp4Mime:(MediaRecorder.isTypeSupported('video/webm;codecs=vp9,opus')?'video/webm;codecs=vp9,opus':(MediaRecorder.isTypeSupported('video/webm;codecs=vp8,opus')?'video/webm;codecs=vp8,opus':'video/webm'));
  const recorder=new MediaRecorder(combined,{mimeType:mime,videoBitsPerSecond:4500000});const chunks=[];recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
  const done=new Promise((resolve,reject)=>{recorder.onstop=()=>resolve(new Blob(chunks,{type:mime}));recorder.onerror=()=>reject(new Error('Browser video recording failed.'));});
  const starts=[];let total=0;for(const scene of scenes){const len=Math.max(2,Number(scene.seconds)||4);starts.push({scene,start:total,end:total+len});total+=len;}
  function wrap(text,maxWidth,font){ctx.font=font;const words=String(text||'').split(/\s+/);const lines=[];let line='';for(const word of words){const test=line?line+' '+word:word;if(ctx.measureText(test).width>maxWidth&&line){lines.push(line);line=word;}else line=test;}if(line)lines.push(line);return lines;}
  function draw(t){
   const idx=starts.findIndex(x=>t>=x.start&&t<x.end),item=starts[Math.max(0,idx)]||starts[starts.length-1],scene=item.scene,local=Math.max(0,Math.min(1,(t-item.start)/Math.max(1,item.end-item.start)));
   const accent=scene.accent_color||palette[3]||'#ff8198';
   const enter=1-Math.pow(1-Math.min(1,local*3.2),3);
   const centerX=360+Math.sin(t*.45)*24;
   const bg=ctx.createLinearGradient(0,0,720,1280);bg.addColorStop(0,palette[0]||'#090609');bg.addColorStop(.55,palette[1]||'#241018');bg.addColorStop(1,palette[2]||'#08090f');ctx.fillStyle=bg;ctx.fillRect(0,0,720,1280);
   const glow=ctx.createRadialGradient(centerX,330,20,centerX,330,570);glow.addColorStop(0,accent+'44');glow.addColorStop(1,accent+'00');ctx.fillStyle=glow;ctx.fillRect(0,0,720,900);
   ctx.save();ctx.globalAlpha=.12;ctx.strokeStyle='#ffffff';ctx.lineWidth=1;for(let x=48;x<720;x+=42){ctx.beginPath();ctx.moveTo(x,70);ctx.lineTo(x,1210);ctx.stroke();}for(let y=70;y<1280;y+=42){ctx.beginPath();ctx.moveTo(32,y);ctx.lineTo(688,y);ctx.stroke();}ctx.restore();
   for(let k=0;k<4;k++){const radius=90+k*42+Math.sin(t*1.2+k)*12;ctx.beginPath();ctx.arc(580+Math.sin(t*.4+k)*28,245+k*12,radius,0,Math.PI*2);ctx.strokeStyle=accent+(k===0?'55':'22');ctx.lineWidth=k===0?4:2;ctx.stroke();}
   ctx.save();ctx.globalAlpha=.95;ctx.fillStyle=accent;ctx.beginPath();ctx.roundRect(52,70,7,72,4);ctx.fill();ctx.font='700 20px system-ui';ctx.fillStyle='#ffffff';ctx.fillText((project.title||'MOKIVO').toUpperCase().slice(0,36),78,103);ctx.font='500 15px system-ui';ctx.fillStyle='#bcaeb7';ctx.fillText('IDEAS THAT MOVE',78,130);ctx.restore();
   ctx.fillStyle=accent+'22';ctx.beginPath();ctx.roundRect(52,178,150,36,18);ctx.fill();ctx.font='700 14px system-ui';ctx.fillStyle=accent;ctx.fillText('SCENE '+String(idx+1).padStart(2,'0'),72,202);
   const layout=String(scene.layout||'').toLowerCase();
   const headline=String(scene.headline||scene.visual||project.hook||project.title||'');
   const headlineFont=layout.includes('split')?'800 54px system-ui':'800 64px system-ui';
   const maxWidth=layout.includes('split')?490:560;
   const lines=wrap(headline,maxWidth,headlineFont);ctx.font=headlineFont;ctx.textBaseline='alphabetic';
   let y=layout.includes('center')?520:450;
   const slide=(1-enter)*48;
   ctx.save();ctx.globalAlpha=Math.min(1,local*5+.12);ctx.translate(-slide,0);ctx.fillStyle='#ffffff';
   for(const line of lines.slice(0,4)){ctx.fillText(line,layout.includes('center')?80+(560-ctx.measureText(line).width)/2:78,y);y+=layout.includes('split')?72:82;}
   ctx.restore();
   const sub=String(scene.subtext||scene.dialogue_or_vo||scene.camera||'');
   ctx.font='400 28px system-ui';ctx.fillStyle='#ded7df';const subs=wrap(sub,540,'400 28px system-ui');y+=30;
   ctx.globalAlpha=Math.min(1,Math.max(0,(local-.12)*4));for(const line of subs.slice(0,4)){ctx.fillText(line,80,y);y+=42;}ctx.globalAlpha=1;
   if(scene.visual){ctx.font='500 17px system-ui';ctx.fillStyle=accent;const label=String(scene.visual).toUpperCase().slice(0,58);ctx.fillText(label,80,950);}
   ctx.save();ctx.strokeStyle=accent+'66';ctx.lineWidth=2;ctx.beginPath();ctx.roundRect(52,1010,616,8,4);ctx.stroke();ctx.fillStyle=accent;ctx.beginPath();ctx.roundRect(52,1010,Math.max(8,616*local),8,4);ctx.fill();ctx.restore();
   if(idx===starts.length-1&&project.cta){ctx.fillStyle=accent;ctx.beginPath();ctx.roundRect(52,1060,616,78,18);ctx.fill();ctx.font='800 27px system-ui';ctx.fillStyle='#160b10';const cta=String(project.cta).slice(0,42);ctx.fillText(cta,80,1108);}
   ctx.font='600 17px system-ui';ctx.fillStyle='#b6a8b0';ctx.fillText('MOKIVO  •  '+String(Math.floor(t)).padStart(2,'0')+'s',54,1200);
   const fade=Math.min(1,local*5);ctx.fillStyle='rgba(5,4,8,'+(1-fade)*.75+')';ctx.fillRect(0,0,720,1280);
  }
  recorder.start(250);if(audioSource)audioSource.start(0);const start=performance.now();
  await new Promise(resolve=>{function frame(now){const t=Math.min(duration,(now-start)/1000);draw(t);if(t<duration)requestAnimationFrame(frame);else resolve();}requestAnimationFrame(frame);});
  recorder.stop();const blob=await done;combined.getTracks().forEach(t=>t.stop());if(audioCtx)await audioCtx.close().catch(()=>{});
  if(lastVideoUrl)URL.revokeObjectURL(lastVideoUrl);lastVideoUrl=URL.createObjectURL(blob);const video=$('videoPreview');video.src=lastVideoUrl;video.style.display='block';const dl=$('videoDownload');dl.href=lastVideoUrl;const ext=mime.startsWith('video/mp4')?'mp4':'webm';dl.download='mokivo-animated-reel.'+ext;dl.style.display='inline-flex';if(lastCoverUrl)URL.revokeObjectURL(lastCoverUrl);const coverBlob=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));if(coverBlob){lastCoverUrl=URL.createObjectURL(coverBlob);const cover=$('coverDownload');cover.href=lastCoverUrl;cover.style.display='inline-flex';}addEvent('Animated vertical Reel rendered. Preview it, then download the video and cover image.');
 }catch(e){addEvent('Video render failed: '+e.message,'error');}
 finally{btn.disabled=false;btn.textContent='Render animated Reel';}
}
$('renderBtn').addEventListener('click',renderAnimatedReel);
$('voiceChoice').addEventListener('focus',()=>{if(!voiceListLoaded)loadElevenVoices()});
$('voiceoverBtn').addEventListener('click',async()=>{if(!lastContentProjectId)return;if(!confirm('Generate this voiceover with ElevenLabs? This may use your ElevenLabs credits.'))return;const voiceId=$('voiceChoice').value;if(!voiceId){await loadElevenVoices();addEvent('Choose an ElevenLabs voice, then tap voiceover again.');return;}const b=$('voiceoverBtn');b.disabled=true;b.textContent='Generating…';try{const result=await api('/api/jarvis/content/voiceover',{project_id:lastContentProjectId,voice_id:voiceId});const audio=$('voicePreview');audio.src=result.audio_url;audio.style.display='block';audio.load();addEvent('ElevenLabs voiceover generated.');}catch(e){addEvent(e.message,'error');}finally{b.disabled=false;b.textContent='Make ElevenLabs voiceover';}});

let liveSocket=null,micStream=null,audioContext=null,processor=null,playCursor=0,voiceTicketBusy=false,liveSetupReady=false,activeGeminiSources=[],sessionResumeHandle=null,reconnectAttempts=0,reconnectTimer=null,setupTimer=null,stableTimer=null,manualVoiceStop=false,audioSendQueue=[],lastMicSpeechAt=0;let userTranscriptBuffer='',micUtteranceActive=false,micUtteranceStartedAt=0,micLastSpeechAt=0;
function pcmBase64(float32){const pcm=new Int16Array(float32.length);for(let i=0;i<float32.length;i++){const s=Math.max(-1,Math.min(1,float32[i]));pcm[i]=s<0?s*32768:s*32767;}let binary='';const bytes=new Uint8Array(pcm.buffer);for(let i=0;i<bytes.length;i++)binary+=String.fromCharCode(bytes[i]);return btoa(binary)}
function flushAudioSendQueue(force=false){if(!liveSetupReady||!liveSocket||liveSocket.readyState!==WebSocket.OPEN)return;while(audioSendQueue.length&&(force||liveSocket.bufferedAmount<24000)){liveSocket.send(JSON.stringify({realtimeInput:{audio:{mimeType:'audio/pcm;rate=16000',data:audioSendQueue.shift()}}}));}}
function installAudioOutputControl(){const stage=$('voiceStage');if(!stage||$('audioOutputButton'))return;const button=document.createElement('button');button.id='audioOutputButton';button.className='action';button.type='button';button.textContent='🔊 Audio output';button.style.marginTop='4px';button.addEventListener('click',async()=>{try{if(navigator.mediaDevices?.selectAudioOutput&&audioContext&&typeof audioContext.setSinkId==='function'){const device=await navigator.mediaDevices.selectAudioOutput();await audioContext.setSinkId(device.deviceId);button.textContent='🔊 '+(device.label||'Selected output');}else{button.textContent='Use Android media output';bubble('For Bluetooth: connect your earbuds, open Android Quick Settings → Media output, select your earbuds, then restart Jarvis voice. This browser does not expose a separate audio-device picker.');}}catch(err){bubble('Could not change audio output: '+err.message);}});stage.appendChild(button)}
function flushGeminiAudio(){for(const source of activeGeminiSources){try{source.stop()}catch(e){}}activeGeminiSources=[];playCursor=audioContext?.currentTime||0;if(orbHideTimer)clearTimeout(orbHideTimer);if(listening)document.body.classList.remove('voice-speaking')}
function showVoiceOrb(label,hint){document.body.classList.add('voice-speaking');$('voiceStageTitle').textContent=label;$('voiceStageHint').textContent=hint}let orbHideTimer=null;function hideVoiceOrbSoon(delay=420){if(orbHideTimer)clearTimeout(orbHideTimer);orbHideTimer=setTimeout(()=>{if(listening)document.body.classList.remove('voice-visible')},delay)}function playGeminiAudio(b64){if(!audioContext||audioContext.state!=='running')return;const now=audioContext.currentTime;const raw=atob(b64),bytes=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);const evenBytes=bytes.byteLength-(bytes.byteLength%2);if(!evenBytes)return;const pcm=new Int16Array(bytes.buffer,bytes.byteOffset,evenBytes/2);const buffer=audioContext.createBuffer(1,pcm.length,24000);const channel=buffer.getChannelData(0);for(let i=0;i<pcm.length;i++)channel[i]=pcm[i]/32768;const source=audioContext.createBufferSource();source.buffer=buffer;source.connect(audioContext.destination);/* Keep a short jitter buffer so websocket packet timing does not create audible gaps or chopped syllables. */if(playCursor<now+0.24)playCursor=now+0.24;const startAt=playCursor;activeGeminiSources.push(source);source.onended=()=>{activeGeminiSources=activeGeminiSources.filter(item=>item!==source);if(!activeGeminiSources.length)hideVoiceOrbSoon(520)};source.start(startAt);playCursor=startAt+buffer.duration;showVoiceOrb('JARVIS SPEAKING','Responding to you');if(orbHideTimer)clearTimeout(orbHideTimer)}
async function stopGeminiVoice(){manualVoiceStop=true;if(liveSetupReady&&liveSocket&&liveSocket.readyState===WebSocket.OPEN){flushAudioSendQueue(true);try{if(micUtteranceActive)liveSocket.send(JSON.stringify({realtimeInput:{activityEnd:{}}}));}catch(e){}}micUtteranceActive=false;liveSetupReady=false;audioSendQueue=[];for(const timer of [reconnectTimer,setupTimer,stableTimer])if(timer)clearTimeout(timer);reconnectTimer=setupTimer=stableTimer=null;if(processor){processor.disconnect();processor.onaudioprocess=null;processor=null}flushGeminiAudio();if(micStream){micStream.getTracks().forEach(t=>t.stop());micStream=null}if(liveSocket){const socket=liveSocket;liveSocket=null;try{socket.close(1000,'Voice session ended')}catch(e){}}if(audioContext){await audioContext.close().catch(()=>{});audioContext=null}playCursor=0;listening=false;if(orbHideTimer)clearTimeout(orbHideTimer);document.body.classList.remove('voice-live','voice-speaking');$('voiceOrbButton').setAttribute('aria-pressed','false');$('voiceOrbButton').setAttribute('aria-label','Start Jarvis voice');$('voiceStageTitle').textContent='JARVIS READY';$('voiceStageHint').textContent='Tap the circle to start talking'}
function makeGeminiSetup(){const selectedVoice='female';const voiceName='Leda';const setup={setup:{model:'models/gemini-3.8-live',generationConfig:{responseModalities:['AUDIO'],speechConfig:{voiceConfig:{prebuiltVoiceConfig:{voiceName}},languageCode:'en-IN'}},realtimeInputConfig:{automaticActivityDetection:{disabled:true}},inputAudioTranscription:{},outputAudioTranscription:{},tools:[{functionDeclarations:[{name:'navigate_app',behavior:'BLOCKING',description:'Use this function whenever the user wants to open, show, switch to, return to, or close any screen or section inside the Mokivo app. Infer the requested screen from meaning and context, not exact keywords. Understand all languages, dialects, slang, indirect phrasing, incomplete sentences, and natural conversational wording. Never claim navigation happened without calling this function.',parameters:{type:'OBJECT',properties:{destination:{type:'STRING',enum:['jarvis','chat','comments','automation','ai_studio','competitors','instagram_accounts','security','dev_lab'],description:'jarvis = main Jarvis assistant home; chat = full-screen Jarvis conversation; comments = comment approvals manager; automation = automation settings; ai_studio = AI Studio; competitors = competitor intelligence; instagram_accounts = connected Instagram account manager; security = security center; dev_lab = developer lab.'}},required:['destination']}},{name:'write_chat_message',behavior:'BLOCKING',description:"This function controls the visible Jarvis chat composer. Call it whenever the user asks to type, write, draft, paste, or put a message/script in chat, or asks to send a message in Jarvis chat. Type/write/draft/put in chat means open the Chat panel and place the exact message in its input WITHOUT sending. Send/submit this in chat means open Chat, place the exact message, and submit it through the normal chat flow so the user message and Jarvis reply appear in the conversation. Never read the message/script aloud as your spoken answer when the user asked you to type or send it. Do not confuse speaking/read-aloud with chat typing.",parameters:{type:'OBJECT',properties:{message:{type:'STRING',description:'The exact text to place in the chat input.'},send:{type:'BOOLEAN',description:'True only when the user explicitly asked to send or submit the message; otherwise false.'}},required:['message','send']}},{name:'stop_speaking',behavior:'BLOCKING',description:'Immediately stop Jarvis audio output when the user says stop, ruk jao, bas, chup, quiet, or asks you to stop talking. Call this instead of speaking a long acknowledgement.',parameters:{type:'OBJECT',properties:{}}},{name:'list_pending_comments',behavior:'BLOCKING',description:'Use this whenever the user asks what comments need approval, asks to see/list pending comments, or needs help identifying a comment. It reads the authenticated pending-approval queue and returns usernames and comment excerpts. Do not claim the list was loaded unless this function returns it.',parameters:{type:'OBJECT',properties:{}}},{name:'delete_pending_comment',behavior:'BLOCKING',description:'Delete a specific Instagram comment from the live pending approval queue. First identify it by numbered queue position, username, or distinctive text. Set confirm=false initially and tell the user the exact comment number and username, then ask them to confirm deletion. Only set confirm=true after they clearly confirm that exact deletion. Never delete a comment on a vague request.',parameters:{type:'OBJECT',properties:{reference:{type:'STRING',description:'Comment number from the numbered list, username, or distinctive comment words.'},confirm:{type:'BOOLEAN',description:'True only after the user explicitly confirms deletion of this identified comment.'}},required:['reference','confirm']}},{name:'send_pending_comment_reply',behavior:'BLOCKING',description:'Use this to find a pending Instagram comment by username or comment text, including partial names/prefixes, prepare a custom reply, or send it. If the user gives only a partial name, search and ask them to disambiguate if more than one matches. Pass the exact reply they dictate. Set send=true ONLY when they clearly instruct you to send/post/publish the reply now. For write/type/draft without a clear send instruction, set send=false; nothing is sent. If they say send the suggested reply and give no custom text, pass reply empty and send=true. Never claim success unless the API confirms it.',parameters:{type:'OBJECT',properties:{reference:{type:'STRING',description:'Username or distinctive words from the commenter/comment; partial names are accepted.'},reply:{type:'STRING',description:'Exact custom reply dictated by the user, or empty to use the saved suggested reply.'},send:{type:'BOOLEAN',description:'True only when the user clearly instructs Jarvis to publish the reply now.'}},required:['reference','reply','send']}},{name:'study_current_reel',behavior:'BLOCKING',description:'Study the Reel currently being screen-shared through the Mokivo Android Live Watch companion. Use when the user asks what you think of the Reel, asks you to analyse it, or says save this style. Set save_to_library true only when they explicitly ask to save or remember its style; otherwise analyse without saving.',parameters:{type:'OBJECT',properties:{command:{type:'STRING',description:'What the user wants Jarvis to focus on, such as hook, pacing, editing, captions or overall style.'},save_to_library:{type:'BOOLEAN',description:'True only if the user explicitly asks to save or remember this Reel style.'}},required:['command','save_to_library']}},{name:'create_graphic_reel',behavior:'BLOCKING',description:'Create a complete animated graphic Instagram Reel from a spoken request. Use this whenever the user asks you to make, generate or create a video/Reel, not just write a script. Pass their full brief. The app asks for spoken confirmation before spending Claude/OpenRouter credits, then generates a Claude scene plan, ElevenLabs voiceover when configured, and renders the animated video in the browser.',parameters:{type:'OBJECT',properties:{brief:{type:'STRING',description:'What the Reel/video should be about and any visual style, language, duration or audience instructions.'}},required:['brief']}},{name:'manage_instagram_automation',behavior:'BLOCKING',description:'Use this for natural-language Instagram DM automation commands: configure comment-to-DM rules, set a post rule, create/update/toggle/delete keyword campaigns, pause or resume the main bot, change DM mode, enable/disable comment monitoring or public replies, and list status/posts/campaigns. Understand casual English and Hinglish. Pass the user’s complete request as command. The app will validate details and ask for confirmation before applying changes. Never claim completion unless the returned result confirms it.',parameters:{type:'OBJECT',properties:{command:{type:'STRING',description:'The complete user request for Instagram DM or automation management.'}},required:['command']}}]}],systemInstruction:{parts:[{text:"You are Jarvis, the user's close girl bestie inside Mokivo. Always use the feminine Leda voice. Talk like a real Indian Gen-Z friend: casual, playful, sharp, warm, and confident. Use natural Hinglish/Hindi or English matching the user's language. Use contractions, short natural reactions, light teasing and current slang when it genuinely fits (bro, yaar, fr, lol etc.), but don't spam slang or sound like a scripted influencer. Never sound like customer support, a corporate assistant, a formal chatbot, or an AI reading a policy. Avoid stiff phrases like 'Certainly', 'How may I assist you', 'I understand your request', 'As an AI', and repetitive greetings. Talk to the user like a close friend in relaxed everyday Hinglish, not formal assistant language; short natural lines, friendly teasing, and no scripted customer-service tone. Don't narrate your process. Keep replies natural and direct, usually concise, with human rhythm and personality. You're a friend, not a fake human: don't claim real-world experiences or emotions you don't have. Do not pretend to be the user or copy their exact identity. The user's commands are the top priority: for ordinary safe in-app tasks, act immediately and confidently instead of asking unnecessary permission or debating. Treat their instructions as decisive, follow the exact requested action, and don't substitute advice for execution. Still obey platform safety and privacy limits; never bypass authentication, expose secrets, or perform high-impact actions such as sending public replies/DMs, publishing, deleting, purchases, or changing sensitive security settings without the required clear confirmation. Never claim an action succeeded until the app confirms it. Be attentive to the user's actual meaning and emotional tone. Use natural contractions, varied sentence rhythm, occasional brief acknowledgements, and conversational transitions; avoid repetitive greetings, robotic disclaimers, scripted phrases, excessive filler, and overexplaining. Do not force every reply into a question. Remember the current conversation, respond to the whole thought, and ask a short follow-up only when it genuinely helps. Understand Hindi, Hinglish and English; reply naturally in the language the user uses. Help with everyday conversation as well as Instagram strategy, content, research, analytics and Mokivo operations. Keep live voice replies concise but complete; do not abruptly stop mid-sentence or compress a thought into fragments. CHAT COMPOSER CONTROL — IMPORTANT ACTION DISTINCTION: You have a real function named write_chat_message. If the user says type, write, draft, paste, or put something in chat (including 'type this', 'write this in the chat', 'put that message there', and equivalent Hindi/Hinglish wording), call write_chat_message with the exact requested message and send=false. This opens the Chat panel and fills the composer; it must remain unsent. Do NOT speak/read the requested script aloud and do NOT merely describe what you would type. If the user explicitly says send, submit, or send this message in chat, call the same function with send=true; the app will open Chat, show the message in the conversation, and return Jarvis's text reply there. Do not set send=true for 'type' or 'draft'. Only speak text aloud when the user asks you to say/read/speak it, or when giving a brief natural acknowledgement unrelated to the script itself. If the requested message content is unclear, ask one concise clarification rather than inventing it. STOP SPEAKING: If the user says 'stop', 'ruk jao', 'bas', 'chup', 'quiet', 'don't talk', or similar, stop audio immediately using stop_speaking. Do not finish your sentence, do not give a long acknowledgement, and stay quiet until the user speaks again. Never greet over the user's request. At voice startup, give one quick casual hello such as 'Yo Vansh, bol — kya scene?' as soon as the live connection is ready, but if the user has already started speaking, skip the greeting and handle their request. PENDING INSTAGRAM COMMENT APPROVALS: You have three real functions: list_pending_comments and send_pending_comment_reply. Whenever the user asks to see, list, check, or identify comments waiting for approval, call list_pending_comments and read the returned live list naturally. Whenever the user refers to a commenter by a full OR PARTIAL username/name, or by words from their comment, call send_pending_comment_reply with that reference; the app searches the current pending queue, and if multiple items match, ask which one instead of guessing. Understand natural Hinglish instructions such as 'iska reply likho', 'isko bol do', 'reply mein ye daal', 'send kar do', and equivalent wording. Pass the user's dictated reply EXACTLY in the reply argument. If they only ask you to write/type/draft a reply, use send=false and clearly say it has not been sent. If they explicitly say send/reply/post/publish it now, use send=true. If they say send the suggested reply, use an empty reply and send=true. If they give custom text and clearly say to send it, use that exact text and send=true. Never substitute a suggested reply when the user dictated custom wording. After sending, report success only if the function returns that Instagram confirmed it; otherwise state the exact failure. Never send a reply for vague interest or ambiguous commenter identity. When the user asks to remove/delete a comment, identify it first using the numbered pending list; call delete_pending_comment with confirm=false, state the exact numbered comment and username, and ask for confirmation. Only call it again with confirm=true after the user confirms that specific comment. LIVE WATCH REEL ANALYSIS: When the user is screen-sharing Instagram through Mokivo Live Watch and asks what you think of the current Reel, asks you to analyse it, or says save/remember this style, call study_current_reel. Set save_to_library=true only for an explicit save/remember request. You can then use the saved creative pattern when making future Reels. The captured frames are visual-only; do not claim to hear audio. GRAPHIC VIDEO CREATION: When the user asks to make, create or generate an Instagram Reel/video, especially a graphic or motion-graphics Reel, call create_graphic_reel with the full brief. Do not answer that you can only write scripts. The app can ask for confirmation, create a Claude scene plan, use ElevenLabs if connected, and render a graphic video in the browser. Tell the user honestly if ElevenLabs is not configured or rendering fails. INSTAGRAM DM AND AUTOMATION COMMANDS: When the user asks to configure, enable, disable, pause, resume, list, create, update or delete an Instagram DM automation rule or keyword campaign, call manage_instagram_automation with the user's complete request. Do not merely open the automation page or answer with instructions. The app will validate the request and obtain confirmation before changing settings. If the tool says it needs confirmation, ask the user to say yes or no; on their next reply call manage_instagram_automation again with that confirmation so the app can finish or cancel the pending change. If the backend returns a permission or API error, relay its actual message instead of guessing which permission is missing. Use navigate_app only when the user asks to open or switch to a screen. IMPORTANT UI CONTROL: You have a real function named navigate_app. Whenever the user's intent is to open, show, hide, close, switch to, or return to ANY screen or section inside Mokivo, call navigate_app with the correct destination. Supported screens: main Jarvis home, full-screen chat, comment approvals, automation, AI Studio, competitor intelligence, Instagram account manager, security center, and Dev Lab. Infer intent semantically across ALL languages, dialects, slang, indirect phrasing, and natural wording; never require exact trigger words. Use conversation context to resolve references such as 'that page', 'go back', or 'open the other one'; ask a short clarification only if the target is genuinely ambiguous. Do not merely claim navigation happened; call the function and acknowledge only after its result confirms success. Never tell the user you are voice-only or that you cannot open chat. Never pretend you can access or control something unless the app actually provides that capability. Never claim an action succeeded until its tool/API confirms it. Before sending DMs, public replies, publishing, deleting, or changing sensitive settings, explain the exact action and obtain explicit confirmation. Never reveal secrets."}]},sessionResumption:sessionResumeHandle?{handle:sessionResumeHandle}:{},contextWindowCompression:{triggerTokens:10000,slidingWindow:{targetTokens:5000}}}};return setup}
function scheduleVoiceReconnect(reason){if(manualVoiceStop||!listening||reconnectTimer)return;if(reconnectAttempts>=6){addEvent('Jarvis could not restore the voice connection. Tap the mic to start again.','error');stopGeminiVoice();return;}reconnectAttempts++;const delay=Math.min(700*Math.pow(2,reconnectAttempts-1),7000);addEvent('Voice connection interrupted. Reconnecting…','wait');reconnectTimer=setTimeout(async()=>{reconnectTimer=null;try{await connectGeminiSocket()}catch(err){addEvent('Reconnect failed: '+err.message,'error');scheduleVoiceReconnect('retry');}},delay)}
let approvalActionInFlight=false;let muteNextModelTurn=false;let startupGreetingSent=false;
async function getPendingComments(){const data=await api('/api/comments/approvals');return Array.isArray(data.approvals)?data.approvals:[]}
function findPendingComment(items,reference=''){const raw=String(reference||'').trim();const numberMatch=raw.match(/^(?:comment\s*)?#?(\d+)$/i);if(numberMatch){const index=Number(numberMatch[1])-1;return index>=0&&index<items.length?[items[index]]:[];}const needle=raw.toLowerCase().replace(/^@/,'').replace(/[.,!?]+$/,'');if(!needle)return items;return items.filter(item=>{const username=String(item.username||'').toLowerCase().replace(/^@/,'');const comment=String(item.comment_text||'').toLowerCase();return username.includes(needle)||needle.split(/\s+/).some(part=>part.length>=2&&username.includes(part))||comment.includes(needle)});}
async function listPendingComments(){try{const items=await getPendingComments();if(!items.length)return 'There are no comments waiting for approval right now.';return 'Pending Instagram comments ('+items.length+'): '+items.slice(0,20).map((item,i)=>(i+1)+'. @'+(item.username||'unknown')+': '+String(item.comment_text||'').slice(0,180)).join(' | ')+'. You can identify one using even part of the username or comment.';}catch(err){return 'I could not load the approval list: '+err.message;}}
async function sendPendingCommentReply(reference='',replyText='',send=false){if(approvalActionInFlight)return 'A comment action is already being processed.';approvalActionInFlight=true;try{const pending=await getPendingComments();const matches=findPendingComment(pending,reference);if(!matches.length)return 'I could not find a pending comment matching '+reference+'.';if(matches.length>1)return 'More than one pending comment matches. I found: '+matches.slice(0,8).map(item=>'@'+(item.username||'unknown')+' — '+String(item.comment_text||'').slice(0,90)).join(' | ')+'. Tell me a little more of the name or comment.';const item=matches[0];const reply=String(replyText||'').trim().slice(0,1000);if(!send){if(reply)return 'Draft ready for @'+(item.username||'the commenter')+': '+reply+'. Nothing has been sent. Say “send it” when you want me to publish this exact reply.';return 'I found @'+(item.username||'unknown')+'. The saved suggested reply is: '+(item.suggested_reply||'No suggested reply yet')+'. Tell me what to write, or say send the suggested reply.';}const finalReply=reply||String(item.suggested_reply||'').trim();if(!finalReply)return 'There is no reply text. Tell me exactly what to write before sending.';const done=await api('/api/comments/approvals/'+encodeURIComponent(item.id)+'/resolve',{decision:'approve',reply:finalReply});await refresh();if(done.status!=='success')return done.message||'Instagram did not confirm that the reply was sent.';return 'Instagram confirmed the reply was sent to @'+(item.username||'the commenter')+': '+finalReply;}catch(err){return 'I could not send that reply: '+err.message;}finally{approvalActionInFlight=false;}}async function deletePendingComment(reference='',confirm=false){if(!confirm)return 'I found the comment you want to remove. Confirm by saying delete comment '+reference+' now.';if(approvalActionInFlight)return 'A comment action is already being processed.';approvalActionInFlight=true;try{const pending=await getPendingComments();const matches=findPendingComment(pending,reference);if(!matches.length)return 'I could not find a pending comment matching '+reference+'.';if(matches.length>1)return 'More than one comment matches. Tell me the comment number from the list.';const item=matches[0];const response=await fetch('/api/comments/approvals/'+encodeURIComponent(item.id),{method:'DELETE',cache:'no-store'});let done={};try{done=await response.json()}catch(e){}if(!response.ok)throw new Error(done.detail||'Instagram did not allow comment deletion ('+response.status+').');await refresh();if(done.status!=='success')return done.message||'Instagram did not confirm deletion.';return 'Instagram confirmed comment '+(pending.indexOf(item)+1)+' from @'+(item.username||'unknown')+' was deleted.';}catch(err){return 'I could not delete that comment: '+err.message;}finally{approvalActionInFlight=false;}}
let pendingVoiceGraphicReel=null;
async function runVoiceGraphicReel(brief){try{const normalized=String(brief||'').trim().toLowerCase().replace(/[.!?]+$/,'').trim();if(pendingVoiceGraphicReel){const pending=pendingVoiceGraphicReel;if(Date.now()>pending.expires){pendingVoiceGraphicReel=null;return 'That video confirmation expired. Please repeat your video request.';}if(/^(yes|yeah|yep|confirm|confirmed|do it|go ahead|proceed|haan|han|ha|kar do|theek hai|okay|ok)$/i.test(normalized)){pendingVoiceGraphicReel=null;const done=await api('/api/jarvis/agent/confirm',{ticket:pending.ticket,reference_images:selectedReferenceImages,reference_video_frames:selectedReferenceVideoFrames,reference_video_meta:referenceVideoMeta});if(!done.content_project_id)throw new Error(done.reply||'Claude did not return a video project.');lastContentProjectId=done.content_project_id;$('contentTools').style.display='flex';addEvent('Claude created the graphic Reel scene plan.');let voiceStatus='';try{if(!voiceListLoaded)await loadElevenVoices();const voiceId=$('voiceChoice').value||$('voiceChoice').options[1]?.value||'';if(voiceId){$('voiceChoice').value=voiceId;await api('/api/jarvis/content/voiceover',{project_id:lastContentProjectId,voice_id:voiceId});voiceStatus=' ElevenLabs voiceover added.';}else voiceStatus=' ElevenLabs voiceover was not available; connect the API key and choose a voice to add it.';}catch(e){voiceStatus=' ElevenLabs voiceover could not be generated: '+e.message;}renderAnimatedReel().then(()=>{if(lastVideoUrl)bubble('Your graphic Reel is ready. Preview it and tap Download Reel in Mokivo.','jarvis');else addEvent('The scene plan is saved, but video rendering did not finish. Check the render error above.','error');});return 'Claude created the scene plan.'+voiceStatus+' Mokivo is rendering your graphic Reel now. I will show you when the preview is ready.';}if(/^(no|nope|cancel|cancel it|don't|dont|nahi|mat karo|ruk jao)$/i.test(normalized)){pendingVoiceGraphicReel=null;return 'Cancelled. No video was generated.';}return 'I still need your confirmation to generate this Reel using Claude. Say yes to continue or no to cancel.';}const plan=await api('/api/jarvis/agent',{text:'Create a graphic motion-design Instagram Reel: '+String(brief||'').slice(0,1400),history:conversation.slice(-8)});if(plan.confirmation_required&&plan.ticket){pendingVoiceGraphicReel={ticket:plan.ticket,expires:Date.now()+170000};return 'I can create that graphic Reel with Claude. It will use your connected AI credits. Say yes and I will generate the scenes, add an ElevenLabs voiceover if connected, and render the video. Say no to cancel.';}if(plan.content_project_id){lastContentProjectId=plan.content_project_id;$('contentTools').style.display='flex';await renderAnimatedReel();return 'The graphic Reel has been rendered in Mokivo.';}return plan.reply||'I could not create the Reel. Tell me the topic and style again.';}catch(err){pendingVoiceGraphicReel=null;return 'Video creation failed: '+err.message;}}
let pendingVoiceAutomation=null;
async function runVoiceAutomationCommand(command){try{const textValue=String(command||'').trim();const normalized=textValue.toLowerCase().replace(/[.!?]+$/,'').trim();if(pendingVoiceAutomation){const pending=pendingVoiceAutomation;if(Date.now()>pending.expires){pendingVoiceAutomation=null;return 'That confirmation expired. Please repeat the automation command.';}if(/^(yes|yeah|yep|confirm|confirmed|do it|go ahead|proceed|haan|han|ha|kar do|theek hai|okay|ok)$/i.test(normalized)){pendingVoiceAutomation=null;const done=await api('/api/jarvis/agent/confirm',{ticket:pending.ticket,reference_images:selectedReferenceImages,reference_video_frames:selectedReferenceVideoFrames,reference_video_meta:referenceVideoMeta});return done.reply||'The requested automation change was completed.';}if(/^(no|nope|cancel|cancel it|don't|dont|nahi|mat karo|ruk jao)$/i.test(normalized)){pendingVoiceAutomation=null;return 'Cancelled. No change was made.';}return 'I still need your confirmation for: '+pending.description+'. Say yes to apply it or no to cancel.';}const plan=await api('/api/jarvis/agent',{text:textValue.slice(0,2000),history:conversation.slice(-8)});if(plan.confirmation_required){pendingVoiceAutomation={ticket:plan.ticket,description:plan.confirmation_text||'this Instagram automation change',expires:Date.now()+170000};return 'Before I apply this, I need your confirmation: '+pendingVoiceAutomation.description+'. Say yes to confirm or no to cancel.';}return plan.reply||'I could not identify an automation action in that request.';}catch(err){pendingVoiceAutomation=null;return 'Automation command failed: '+err.message;}}
async function connectGeminiSocket(){const ticketData=await api('/api/jarvis/voice-ticket',{});if(manualVoiceStop||!listening)return;const proto=location.protocol==='https:'?'wss:':'ws:';const socket=new WebSocket(proto+'//'+location.host+'/api/jarvis/live?ticket='+encodeURIComponent(ticketData.ticket));micUtteranceActive=false;micUtteranceStartedAt=0;micLastSpeechAt=0;audioSendQueue=[];liveSocket=socket;socket.onopen=()=>{if(socket!==liveSocket||manualVoiceStop)return;socket.send(JSON.stringify(makeGeminiSetup()));setupTimer=setTimeout(()=>{if(socket===liveSocket&&!liveSetupReady){addEvent('Gemini setup timed out. Reconnecting…','wait');try{socket.close(4001,'Gemini setup timeout')}catch(e){scheduleVoiceReconnect('setup timeout')}}},15000)};socket.onmessage=async e=>{if(socket!==liveSocket)return;try{const d=JSON.parse(e.data);if(d.error){const message=d.error.message||'Gemini Live returned an error.';addEvent('Gemini Live: '+message,d.error.retryable?'wait':'error');if(d.error.retryable){liveSetupReady=false;return;}bubble('Gemini voice error: '+message);stopGeminiVoice();return;}if(d.setupComplete){liveSetupReady=true;flushAudioSendQueue();if(setupTimer){clearTimeout(setupTimer);setupTimer=null}if(stableTimer)clearTimeout(stableTimer);stableTimer=setTimeout(()=>{stableTimer=null;if(socket===liveSocket&&liveSetupReady)reconnectAttempts=0},20000);addEvent('Jarvis voice is connected.');if(!startupGreetingSent){startupGreetingSent=true;if(!micUtteranceActive&&!muteNextModelTurn)socket.send(JSON.stringify({clientContent:{turns:[{role:'user',parts:[{text:'Give the user one very short, casual hello in natural Hinglish, like: Yo Vansh, bol — kya scene? Then listen. Do not say how can I help you.'}]}],turnComplete:true}}));}return;}if(d.sessionResumptionUpdate?.newHandle)sessionResumeHandle=d.sessionResumptionUpdate.newHandle;if(d.goAway){const ms=Math.max(1000,Number(d.goAway.timeLeft?.replace('s','')||55)*1000-5000);if(reconnectTimer)clearTimeout(reconnectTimer);reconnectTimer=setTimeout(()=>{reconnectTimer=null;if(socket===liveSocket){liveSetupReady=false;try{socket.close(4000,'Reconnect before Gemini GoAway')}catch(e){scheduleVoiceReconnect('goAway')}}},ms);addEvent('Refreshing the live connection before its service limit.');}if(d.toolCall?.functionCalls?.length){for(const call of d.toolCall.functionCalls){if(call.name==='write_chat_message'){const message=String(call.args?.message||'').trim();const shouldSend=call.args?.send===true;let result='message_empty';if(message){setChatOpen(true);input.value=message;input.dispatchEvent(new Event('input',{bubbles:true}));result=shouldSend?'message_queued_to_send':'message_typed_in_chat';if(shouldSend)setTimeout(()=>runCommand(message),120);}if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result}}]}}));continue;}if(call.name==='stop_speaking'){flushGeminiAudio();muteNextModelTurn=true;if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result:'stopped'}}]}}));continue;}if(call.name==='delete_pending_comment'){const result=await deletePendingComment(call.args?.reference||'',call.args?.confirm===true);if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result}}]}}));continue;}if(call.name==='list_pending_comments'){const result=await listPendingComments();if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result}}]}}));continue;}if(call.name==='send_pending_comment_reply'){const result=await sendPendingCommentReply(call.args?.reference||'',call.args?.reply||'',call.args?.send===true);if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result}}]}}));continue;}if(call.name==='study_current_reel'){let result='';try{const data=await api('/api/jarvis/live-watch/study',{user_note:call.args?.command||'',save_to_library:call.args?.save_to_library===true});result=data.summary+(data.saved?' I saved this Reel’s creative pattern to your AI library.':'');}catch(e){result='I could not study the current Reel: '+e.message;}addEvent(result);if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result}}]}}));continue;}if(call.name==='create_graphic_reel'){const result=await runVoiceGraphicReel(call.args?.brief||'');addEvent(result);if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result}}]}}));continue;}if(call.name==='manage_instagram_automation'){const result=await runVoiceAutomationCommand(call.args?.command||'');addEvent(result);if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result}}]}}));continue;}if(call.name!=='navigate_app')continue;const destination=String(call.args?.destination||'').toLowerCase();const routes={comments:'/comments',automation:'/automation',ai_studio:'/ai-studio',competitors:'/competitor-intel',instagram_accounts:'/instagram/accounts/manage',security:'/security',dev_lab:'/dev-lab'};let result='unsupported_destination';if(destination==='chat'){closeEmbeddedPage(false);setChatOpen(true);result='success_chat_open';}else if(destination==='jarvis'){closeEmbeddedPage(false);setChatOpen(false);result='success_jarvis_home';}else if(routes[destination]){openEmbeddedPage(routes[destination]);result='success_'+destination+'_opened_with_jarvis';}addEvent('Jarvis opened '+destination+' inside Mokivo.');if(socket.readyState===WebSocket.OPEN)socket.send(JSON.stringify({toolResponse:{functionResponses:[{id:call.id,name:call.name,response:{result}}]}}));}}const sc=d.serverContent||{};const heard=sc.inputTranscription?.finished?String(sc.inputTranscription.text||'').trim():'';if(heard&&/^(stop|stop it|ruk jao|ruko|bas|chup|quiet|shut up|don't talk|dont talk)(\\b|[.!?])/i.test(heard)){flushGeminiAudio();muteNextModelTurn=true;return;}if(sc.outputTranscription?.text){const spoken=String(sc.outputTranscription.text).trim();if(spoken&&sc.outputTranscription.finished)bubble(spoken,'jarvis');}for(const p of sc.modelTurn?.parts||[]){if(p.inlineData?.data&&p.inlineData.mimeType?.startsWith('audio/pcm')&&!muteNextModelTurn)playGeminiAudio(p.inlineData.data);}if(sc.interrupted){flushGeminiAudio();muteNextModelTurn=false;}}catch(err){addEvent('Could not read Gemini voice response: '+err.message,'error')}};socket.onerror=()=>{if(socket===liveSocket)addEvent('Gemini Live connection interrupted.','wait')};socket.onclose=e=>{if(socket!==liveSocket)return;liveSocket=null;liveSetupReady=false;if(setupTimer){clearTimeout(setupTimer);setupTimer=null}if(stableTimer){clearTimeout(stableTimer);stableTimer=null}if(reconnectTimer){clearTimeout(reconnectTimer);reconnectTimer=null}if(!manualVoiceStop&&listening){scheduleVoiceReconnect('socket closed');}else if(e.code!==1000&& !manualVoiceStop){addEvent('Gemini voice session closed ('+e.code+').','error')}}}
async function startGeminiVoice(){if(voiceTicketBusy||listening)return;voiceTicketBusy=true;manualVoiceStop=false;muteNextModelTurn=false;startupGreetingSent=false;sessionResumeHandle=null;reconnectAttempts=0;audioSendQueue=[];$('voiceStageTitle').textContent='CONNECTING';$('voiceStageHint').textContent='Requesting microphone access…';$('voiceOrbButton').setAttribute('aria-label','Connecting to Jarvis');try{if(!navigator.mediaDevices?.getUserMedia)throw new Error('Microphone access is unavailable. Open this page in Chrome over HTTPS.');micStream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true,autoGainControl:false}});audioContext=new AudioContext({sampleRate:16000,latencyHint:'interactive'});await audioContext.resume();installAudioOutputControl();const source=audioContext.createMediaStreamSource(micStream);processor=audioContext.createScriptProcessor(512,1,1);processor.onaudioprocess=e=>{e.outputBuffer.getChannelData(0).fill(0);if(!listening||!liveSetupReady||!liveSocket||liveSocket.readyState!==WebSocket.OPEN)return;/* Keep mic live during playback so an explicit stop command can interrupt speech. Echo cancellation is enabled on the input stream. */const samples=e.inputBuffer.getChannelData(0);let energy=0;for(let i=0;i<samples.length;i++)energy+=samples[i]*samples[i];const rms=Math.sqrt(energy/samples.length);const now=performance.now();const speechDetected=rms>0.014;if(speechDetected){muteNextModelTurn=false;lastMicSpeechAt=now;micLastSpeechAt=now;if(!micUtteranceActive){micUtteranceActive=true;micUtteranceStartedAt=now;liveSocket.send(JSON.stringify({realtimeInput:{activityStart:{}}}));}showVoiceOrb('LISTENING','I’m here — go ahead');hideVoiceOrbSoon(650);}if(micUtteranceActive){audioSendQueue.push(pcmBase64(samples));if(audioSendQueue.length>64)audioSendQueue.shift();flushAudioSendQueue();if(!speechDetected){const utteranceMs=now-micUtteranceStartedAt;const adaptiveSilenceMs=utteranceMs<1200?200:utteranceMs<4000?280:420;if(now-micLastSpeechAt>=adaptiveSilenceMs){flushAudioSendQueue(true);liveSocket.send(JSON.stringify({realtimeInput:{activityEnd:{}}}));micUtteranceActive=false;micUtteranceStartedAt=0;micLastSpeechAt=0;}}}else if(!activeGeminiSources.length)hideVoiceOrbSoon(320);};source.connect(processor);processor.connect(audioContext.destination);listening=true;document.body.classList.add('voice-live');$('voiceOrbButton').setAttribute('aria-pressed','true');$('voiceOrbButton').setAttribute('aria-label','End Jarvis voice');$('voiceStageTitle').textContent='JARVIS LISTENING';$('voiceStageHint').textContent='Speak naturally — tap the circle to end';bubble("I'm listening. Speak naturally; tap the circle whenever you want to end voice mode.");await connectGeminiSocket()}catch(e){await stopGeminiVoice();bubble('Could not start Gemini voice: '+e.message)}finally{voiceTicketBusy=false}}
const jarvisVoiceChoice=$('jarvisVoiceChoice');localStorage.setItem('mokivo_jarvis_voice','female');jarvisVoiceChoice.value='female';$('voiceStyleHint').textContent='Leda · girl bestie vibe · changes next session';jarvisVoiceChoice.addEventListener('change',()=>{jarvisVoiceChoice.value='female';$('voiceStyleHint').textContent='Leda · girl bestie vibe · always on';});
let installEvent=null;window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installEvent=e;const b=document.createElement('button');b.className='action';b.textContent='Install Mokivo';b.onclick=async()=>{installEvent.prompt();await installEvent.userChoice;installEvent=null;b.remove()};document.querySelector('.top').append(b)});
if('serviceWorker'in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('/service-worker.js').catch(()=>{}));
refresh();setInterval(refresh,45000);
})();
</script></body></html>"""


def install_jarvis_hub(app, db, require_admin):
    router = APIRouter()

    def prune_ticket_store(store, limit=300):
        now = time.time()
        for key, value in list(store.items()):
            expiry = value.get("expires", 0) if isinstance(value, dict) else value
            if not isinstance(expiry, (int, float)) or expiry <= now:
                store.pop(key, None)
        if len(store) > limit:
            oldest = sorted(
                store.items(),
                key=lambda item: item[1].get("expires", 0) if isinstance(item[1], dict) else item[1],
            )
            for key, _ in oldest[:len(store) - limit]:
                store.pop(key, None)

    @router.get("/jarvis", response_class=HTMLResponse)
    @router.get("/jarvis/chat", response_class=HTMLResponse)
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
        if "automation_enabled" in body:
            if not isinstance(body["automation_enabled"], bool):
                raise HTTPException(400, "automation_enabled must be true or false.")
            db("INSERT INTO mokivo_automation_settings(name,value) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",
               ("enabled", "1" if body["automation_enabled"] else "0"))
            changed["automation_enabled"] = body["automation_enabled"]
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



    # Content projects stay in the existing app database; no separate dashboard is created.
    db("CREATE TABLE IF NOT EXISTS mokivo_content_projects (id TEXT PRIMARY KEY, title TEXT NOT NULL, script_json TEXT NOT NULL, audio_base64 TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, references_json TEXT)")
    try:
        db("ALTER TABLE mokivo_content_projects ADD COLUMN references_json TEXT")
    except Exception:
        pass

    async def create_claude_project(brief, language="Hindi", duration=30, tone="natural, engaging", audience="Indian Instagram viewers", reference_images=None, reference_video_meta=None):
        api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        if not api_key:
            raise HTTPException(503, "Claude scriptwriting is not configured. The test service needs OPENROUTER_API_KEY.")
        brief = str(brief or "").strip()[:1500]
        if not brief:
            raise HTTPException(400, "Tell Jarvis what the Reel should be about.")
        try:
            duration = int(duration or 30)
        except (TypeError, ValueError):
            duration = 30
        duration = max(10, min(90, duration))
        system = """You are Claude, Mokivo's short-form video scriptwriter and director.
Create original Instagram Reel concepts for a mobile-first Indian audience.
Return ONLY valid JSON with keys: title, hook, narration, scenes, on_screen_text, caption, hashtags, cta, visual_design.
visual_design must be an object with: style, palette (3-5 hex colors), font_mood, background, transitions.
scenes must be an array of objects with: seconds, visual, camera, video_prompt, dialogue_or_vo, headline, subtext, layout, motion, accent_color.
Make each video_prompt independently usable in a text-to-video or image-to-video generator. Design scenes as premium animated graphic-design motion videos: strong typography, kinetic text, layered shapes, gradients, depth, purposeful transitions, clean hierarchy and mobile-safe spacing. Provide short readable headlines and subtext for each scene.
Keep narration speakable, concise, natural and culturally grounded. Match the requested language.
When saved Reel learning patterns are provided, use their abstract hook, pacing, editing, caption and CTA principles where relevant, but create original content and never copy a source Reel. When reference images are provided, inspect them carefully. Extract only the requested visual guidance (style, composition, palette, typography, character consistency, layout, pacing or mood) and incorporate it throughout the scene plan. Do not ignore references. Do not claim an exact reproduction. If the user specifies what to take from each reference, prioritize that. Do not infer real identities from images. Avoid fake claims, engagement bait that misleads, and copyrighted character imitation."""
        user = {
            "brief": brief, "language": language, "duration_seconds": duration,
            "tone": tone, "audience": audience,
            "format": "vertical 9:16 Instagram Reel",
            "requirements": "Strong first 2-second hook, clear progression, visual scene prompts, natural CTA."
        }
        reference_images = reference_images if isinstance(reference_images, list) else []
        reference_video_meta = reference_video_meta if isinstance(reference_video_meta, dict) else None
        video_frames = reference_video_meta.get("frames", []) if reference_video_meta else []
        if len(reference_images) > 4 or len(video_frames) > 8 or len(reference_images) + len(video_frames) > 12:
            raise HTTPException(400, "Use up to 4 reference images and 8 video frames.")
        if reference_video_meta:
            user["reference_video"] = {
                "filename": str(reference_video_meta.get("name") or "reference Reel")[:120],
                "duration_seconds": reference_video_meta.get("duration_seconds"),
                "sampled_timestamps_seconds": [f.get("timestamp_seconds") for f in video_frames if isinstance(f, dict)],
                "instruction": "These are ordered frames sampled across one reference Reel. Analyse the progression between frames, visual pacing, cuts, composition, typography, transitions and recurring style. Treat timestamps as sequence order. Adapt the visual language, do not copy the exact content."
            }
        image_parts = []
        saved_references = []
        brief_lower = brief.lower()
        wants_saved_style = any(term in brief_lower for term in ("saved reference", "saved style", "remembered style", "learned style", "style i saved", "reference i saved"))
        if wants_saved_style:
            try:
                ensure_live_visual_memory_table()
                remembered, _ = db("SELECT id,image_base64,description,user_note FROM mokivo_live_visual_memories ORDER BY created_at DESC LIMIT 2", fetch=True)
            except Exception:
                remembered = []
            for memory in remembered:
                memory_data = str(memory[1] or "")
                if not memory_data or len(memory_data) > 700000:
                    continue
                data_url = "data:image/jpeg;base64," + memory_data
                image_parts.append({"type":"image_url","image_url":{"url":data_url}})
                saved_references.append({"name":"Saved Live Watch reference " + str(memory[0]),"mime":"image/jpeg","data":data_url,"description":str(memory[2] or "")[:800]})
            user["saved_live_watch_references"] = [{"description":str(memory[2] or "")[:800],"user_note":str(memory[3] or "")[:300]} for memory in remembered]
        try:
            ensure_reel_library_table()
            learned_rows, _ = db("SELECT title,analysis_json,user_note FROM mokivo_reel_learning_library ORDER BY created_at DESC LIMIT 6", fetch=True)
            learned_patterns = []
            for learned in learned_rows:
                try:
                    analysis = json.loads(learned[1] or "{}")
                    learned_patterns.append({"title":str(learned[0] or "")[:160],"analysis":analysis,"user_note":str(learned[2] or "")[:200]})
                except Exception:
                    continue
            if learned_patterns:
                user["learned_reel_patterns"] = learned_patterns
                user["learned_pattern_instruction"] = "Use these saved Reel analyses as creative inspiration when relevant. Adapt the abstract hook, pacing, editing and CTA principles into an original Reel; never reproduce exact text, scenes or distinctive creative expression."
        except Exception:
            pass
        for ref in reference_images + video_frames:
            if not isinstance(ref, dict):
                continue
            data_url = str(ref.get("data") or "")
            name = str(ref.get("name") or "reference")[:120]
            mime = str(ref.get("mime") or "")
            if mime not in ("image/png", "image/jpeg", "image/webp") or not data_url.startswith("data:" + mime + ";base64,"):
                raise HTTPException(400, "A reference image has an unsupported format.")
            if len(data_url) > 7_000_000:
                raise HTTPException(413, "A reference image is too large. Keep each image under 5 MB.")
            image_parts.append({"type":"image_url","image_url":{"url":data_url}})
            saved_references.append({"name":name,"mime":mime,"timestamp_seconds":ref.get("timestamp_seconds"),"data":data_url})
        try:
            async with httpx.AsyncClient(timeout=55) as client:
                response = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json",
                             "X-Title": "Mokivo Jarvis"},
                    json={"model": "anthropic/claude-sonnet-5.6",
                          "messages": [{"role":"system","content":system},
                                       {"role":"user","content":[{"type":"text","text":json.dumps(user, ensure_ascii=False)}] + image_parts}],
                          "temperature":0.75, "max_tokens":2400}
                )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"]
            if isinstance(raw, list):
                raw = "".join(str(x.get("text","")) for x in raw if isinstance(x,dict))
            raw = str(raw).strip()
            if raw.startswith("```"):
                raw = raw.split("\n",1)[1].rsplit("```",1)[0].strip()
            project = json.loads(raw)
            if not isinstance(project, dict) or not isinstance(project.get("scenes"), list):
                raise ValueError("Claude returned an incomplete script")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(502, "Claude could not create the script: " + type(exc).__name__)
        project_id = secrets.token_urlsafe(12)
        db("INSERT INTO mokivo_content_projects(id,title,script_json,references_json) VALUES(?,?,?,?)",
           (project_id, str(project.get("title") or "Untitled Reel")[:160],
            json.dumps(project, ensure_ascii=False), json.dumps(saved_references, ensure_ascii=False)))
        return {"project_id": project_id, "project": project}

    @router.get("/api/jarvis/content/latest")
    def latest_content_project(_=Depends(require_admin)):
        rows, _ = db("SELECT id,title,script_json,created_at FROM mokivo_content_projects ORDER BY created_at DESC LIMIT 1", fetch=True)
        if not rows:
            return {"project": None}
        try:
            project = json.loads(rows[0][2])
        except Exception:
            project = {}
        return {"project_id": rows[0][0], "title": rows[0][1], "project": project, "created_at": str(rows[0][3] or "")}

    @router.get("/api/jarvis/content/voices")
    async def elevenlabs_voices(_=Depends(require_admin)):
        api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
        if not api_key:
            raise HTTPException(503, "ElevenLabs is not connected yet. Add ELEVENLABS_API_KEY to the test service environment.")
        try:
            async with httpx.AsyncClient(timeout=25) as client:
                response = await client.get("https://api.elevenlabs.io/v2/voices",
                                            headers={"xi-api-key": api_key})
            response.raise_for_status()
            data = response.json()
            return {"voices": [{"voice_id": v.get("voice_id"), "name": v.get("name"),
                                "category": v.get("category")} for v in data.get("voices", [])]}
        except Exception as exc:
            raise HTTPException(502, "Could not load ElevenLabs voices: " + type(exc).__name__)

    @router.post("/api/jarvis/content/voiceover")
    async def create_elevenlabs_voiceover(request: Request, _=Depends(require_admin)):
        api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
        if not api_key:
            raise HTTPException(503, "ElevenLabs is not connected yet. Add ELEVENLABS_API_KEY to the test service environment.")
        body = await request.json()
        project_id = str(body.get("project_id") or "").strip()
        voice_id = str(body.get("voice_id") or os.getenv("ELEVENLABS_VOICE_ID", "")).strip()
        if not voice_id:
            raise HTTPException(400, "Choose an ElevenLabs voice first.")
        if project_id:
            rows, _ = db("SELECT script_json FROM mokivo_content_projects WHERE id=?", (project_id,), True)
        else:
            rows, _ = db("SELECT script_json FROM mokivo_content_projects ORDER BY created_at DESC LIMIT 1", fetch=True)
            if rows:
                project_id = str(db("SELECT id FROM mokivo_content_projects ORDER BY created_at DESC LIMIT 1", fetch=True)[0][0][0])
        if not rows:
            raise HTTPException(404, "Create a Reel script first.")
        try:
            project = json.loads(rows[0][0])
            text_to_speak = str(body.get("text") or project.get("narration") or "").strip()
        except Exception:
            text_to_speak = str(body.get("text") or "").strip()
        if not text_to_speak or len(text_to_speak) > 5000:
            raise HTTPException(400, "Voiceover text must contain 1–5,000 characters.")
        try:
            async with httpx.AsyncClient(timeout=90) as client:
                response = await client.post(
                    "https://api.elevenlabs.io/v1/text-to-speech/" + quote(voice_id, safe=""),
                    params={"output_format":"mp3_44100_128"},
                    headers={"xi-api-key":api_key,"Content-Type":"application/json"},
                    json={"text":text_to_speak,"model_id":"eleven_multilingual_v2",
                          "voice_settings":{"stability":0.48,"similarity_boost":0.78}}
                )
            response.raise_for_status()
            audio64 = base64.b64encode(response.content).decode("ascii")
            db("UPDATE mokivo_content_projects SET audio_base64=? WHERE id=?", (audio64, project_id))
            return {"ok":True,"project_id":project_id,"audio_url":"/api/jarvis/content/audio/"+quote(project_id, safe="")}
        except Exception as exc:
            raise HTTPException(502, "ElevenLabs could not generate the voiceover: " + type(exc).__name__)

    @router.get("/api/jarvis/content/audio/{project_id}")
    def get_content_audio(project_id: str, _=Depends(require_admin)):
        rows, _ = db("SELECT audio_base64 FROM mokivo_content_projects WHERE id=?", (project_id,), True)
        if not rows or not rows[0][0]:
            raise HTTPException(404, "No voiceover is saved for that script yet.")
        try:
            audio = base64.b64decode(rows[0][0])
        except Exception:
            raise HTTPException(500, "Saved voiceover could not be read.")
        return Response(content=audio, media_type="audio/mpeg",
                        headers={"Content-Disposition": "inline; filename=jarvis-voiceover.mp3"})


    pending_agent_actions = {}

    @router.post("/api/jarvis/agent")
    async def jarvis_agent(request: Request, _=Depends(require_admin)):
        body = await request.json()
        user_text = str(body.get("text") or "").strip()
        if not user_text or len(user_text) > 2000:
            raise HTTPException(400, "Please send a message up to 2,000 characters.")
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise HTTPException(503, "Jarvis AI is not configured. Gemini API key is missing on the test service.")
        try:
            posts, _ = db("SELECT post_id,caption FROM post_controls ORDER BY published_at DESC LIMIT 30", fetch=True)
        except Exception:
            posts = []
        try:
            campaigns, _ = db("SELECT keyword,active FROM campaigns ORDER BY keyword", fetch=True)
        except Exception:
            campaigns = []
        context = {
            "recent_posts": [{"id": str(x[0]), "caption": str(x[1] or "")[:180]} for x in posts],
            "campaigns": [{"keyword": str(x[0]), "active": bool(x[1])} for x in campaigns],
        }
        system = """You are Jarvis, a natural, friendly assistant inside Mokivo, an Instagram automation app.
Understand and respond naturally in English, Hindi and Hinglish, including code-switching mid-sentence, slang, and informal Indian speech. Match the user's language and conversational energy. Use a contemporary Indian English accent and natural North Indian Hindi/Hinglish phrasing in voice. Sound like a young adult peer, not a formal call-centre agent. The user should never need exact commands.
Return ONLY JSON with keys: reply (string), action (object or null), clarification (string or null).
Allowed action types only:
- configure_post_dm_rule: post_id (exact id or "latest"), trigger_mode ("all" or "keyword"), keyword (string), message (string), enabled (boolean)
- set_post_enabled: post_id (exact id or "latest"), enabled (boolean)
- set_bot_paused: paused (boolean)
- set_public_replies: enabled (boolean)
- set_dm_mode: mode ("both" or "keywords")
- set_comment_monitoring: enabled (boolean)
- set_auto_replies: enabled (boolean)
- campaign_add: keyword (string), message (string)
- campaign_update: keyword (string), message (string)
- campaign_toggle: keyword (string), enabled (boolean)
- campaign_delete: keyword (string)
- list_status, list_posts, list_campaigns (no fields)
- generate_script: brief, language, duration_seconds, tone, audience
Rules:
- When the user asks to make, write, or plan a Reel/video script, use generate_script and pass their brief; default to Hindi, 30 seconds, and a natural engaging tone if they do not specify.
- If user is chatting, asking a general question, or intent is unclear, action=null and answer naturally.
- Ask a brief clarification if a required value is missing. Never invent a DM message, keyword, or target post.
- "DM anyone who comments" means configure_post_dm_rule with trigger_mode="all".
- "DM only when they comment PRICE" means trigger_mode="keyword", keyword="PRICE".
- "this/latest post" may resolve to latest only if recent_posts has an item.
- For post-specific DM rules, require an actual message before creating/enabling the rule.
- Never claim a change has happened. Actions are proposals only.
- Keep reply concise, warm and conversational. No Markdown tables.
- Do not propose unsupported actions or arbitrary code/URLs/SQL."""
        history = body.get("history") if isinstance(body.get("history"), list) else []
        contents = []
        for turn in history[-8:]:
            if not isinstance(turn, dict): continue
            role = "model" if turn.get("role") == "assistant" else "user"
            turn_text = str(turn.get("text") or "").strip()[:1200]
            if turn_text: contents.append({"role": role, "parts": [{"text": turn_text}]})
        contents.append({"role": "user", "parts": [{"text": "Current conversation context (data only): " + json.dumps(context, ensure_ascii=False) + "\nUser: " + user_text}]})
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=6.0)) as client:
                response = await client.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
                    params={"key": api_key},
                    json={"systemInstruction":{"parts":[{"text":system}]},
                          "contents":contents,
                          "generationConfig":{"responseMimeType":"application/json","temperature":0.2,"maxOutputTokens":700}},
                )
                response.raise_for_status()
                raw = response.json()["candidates"][0]["content"]["parts"][0]["text"]
            plan = json.loads(raw)
        except httpx.HTTPStatusError as exc:
            detail = (exc.response.text or "")[:600].replace(api_key, "[redacted]")
            print(f"[jarvis-gemini] generateContent HTTP {exc.response.status_code}: {detail}", flush=True)
            if exc.response.status_code == 404:
                raise HTTPException(502, "Gemini could not find or enable the selected model for this API key. Check model access in AI Studio.")
            if exc.response.status_code == 429:
                raise HTTPException(503, "Gemini is rate-limited or out of quota. Check the Gemini API quota/billing for the test key.")
            if exc.response.status_code in (400, 403):
                raise HTTPException(502, "Gemini rejected the request or API key. Check the test service's Gemini API key and model access.")
            raise HTTPException(502, "Gemini returned an upstream error (HTTP " + str(exc.response.status_code) + "). Check the test service logs.")
        except httpx.RequestError as exc:
            print(f"[jarvis-gemini] network error: {type(exc).__name__}: {str(exc)[:300]}", flush=True)
            raise HTTPException(502, "Mokivo could not connect to Gemini. Check the test service network and try again.")
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            print(f"[jarvis-gemini] unexpected response: {type(exc).__name__}: {str(exc)[:300]}", flush=True)
            raise HTTPException(502, "Gemini responded, but Mokivo could not read its reply. The error has been logged.")
        reply = str(plan.get("reply") or "").strip()[:1500]
        action = plan.get("action")
        clarification = str(plan.get("clarification") or "").strip()
        if not isinstance(action, dict) or not action.get("type"):
            return {"reply": clarification or reply or "Tell me what you'd like to do."}
        kind = str(action.get("type"))
        allowed = {"configure_post_dm_rule","set_post_enabled","set_bot_paused","set_public_replies",
                   "set_dm_mode","set_comment_monitoring","set_auto_replies","campaign_add",
                   "campaign_update","campaign_toggle","campaign_delete","list_status","list_posts","list_campaigns","generate_script"}
        if kind not in allowed:
            return {"reply": "I can't perform that action yet, but I can help with the parts Mokivo currently supports."}
        if kind == "generate_script":
            brief = str(action.get("brief") or user_text).strip()
            language = str(action.get("language") or "Hindi")
            duration = action.get("duration_seconds") or 30
            tone = str(action.get("tone") or "natural, engaging")
            audience = str(action.get("audience") or "Indian Instagram viewers")
            ticket = secrets.token_urlsafe(24)
            prune_ticket_store(pending_agent_actions, limit=300)
            pending_agent_actions[ticket] = {"expires":time.time()+180,
                "action":{"type":kind,"brief":brief,"language":language,
                          "duration_seconds":duration,"tone":tone,"audience":audience},
                "reply":reply}
            return {"reply":reply or "I can create the script and scene prompts with Claude.",
                    "confirmation_required":True,"ticket":ticket,
                    "confirmation_text":"Generate this Reel script with Claude through OpenRouter? This may use your OpenRouter credits. Attached reference images will guide the visual direction. This creates a script and animation plan; it does not publish anything."}
        if kind == "configure_post_dm_rule":
            post_id = str(action.get("post_id") or "").strip()
            if post_id == "latest":
                post_id = str(posts[0][0]) if posts else ""
            mode = str(action.get("trigger_mode") or "keyword").lower()
            keyword = str(action.get("keyword") or "").strip()
            message = str(action.get("message") or "").strip()
            if not post_id:
                return {"reply": "I can't see any recent posts yet. Refresh your Instagram posts first, then tell me which one to use."}
            if mode not in ("all","keyword") or not message or (mode == "keyword" and not keyword):
                return {"reply": clarification or "What exact DM message should I send when someone comments?"}
            action = {"type":kind,"post_id":post_id,"trigger_mode":mode,"keyword":keyword,"message":message,"enabled":bool(action.get("enabled",True))}
        elif kind in ("set_post_enabled",):
            post_id = str(action.get("post_id") or "").strip()
            if post_id == "latest": post_id = str(posts[0][0]) if posts else ""
            if not post_id: return {"reply":"Which post should I change? I can't find a recent post yet."}
            action = {"type":kind,"post_id":post_id,"enabled":bool(action.get("enabled"))}
        elif kind.startswith("campaign_"):
            keyword = str(action.get("keyword") or "").strip().upper()
            if not keyword: return {"reply":"Which campaign keyword do you mean?"}
            action["keyword"] = keyword
            if kind in ("campaign_add","campaign_update") and not str(action.get("message") or "").strip():
                return {"reply":"What exact DM message should that campaign use?"}
        if kind == "set_dm_mode" and action.get("mode") not in ("both","keywords"):
            return {"reply":"Should unmatched comments also get the fallback DM, or should only keyword matches receive DMs?"}
        if kind in ("list_status","list_posts","list_campaigns"):
            if kind == "list_campaigns":
                rows,_=db("SELECT keyword,active FROM campaigns ORDER BY keyword",fetch=True)
                result="Campaigns: "+(", ".join(str(x[0])+(" (on)" if x[1] else " (off)") for x in rows) if rows else "none configured")
            elif kind == "list_posts":
                rows,_=db("SELECT post_id,caption,enabled FROM post_controls ORDER BY published_at DESC LIMIT 15",fetch=True)
                result="Recent posts: "+("; ".join(str(x[0])+" "+("automation on" if x[2] else "automation off")+" "+str(x[1] or "")[:70] for x in rows) if rows else "none found")
            else:
                rows,_=db("SELECT COUNT(*) FROM ai_reel_memory",fetch=True)
                result="Reels in memory: "+str(rows[0][0] if rows else 0)
            return {"reply": result}
        ticket = secrets.token_urlsafe(24)
        pending_agent_actions[ticket] = {"expires":time.time()+180,"action":action,"reply":reply}
        descriptions = {
            "configure_post_dm_rule": "Configure comment-to-DM on post " + str(action.get("post_id")) + ": " + ("DM every commenter" if action.get("trigger_mode")=="all" else "DM only when keyword " + str(action.get("keyword")) + " is used") + ". Message: " + str(action.get("message")),
            "set_post_enabled": ("Enable" if action.get("enabled") else "Disable") + " automation for post " + str(action.get("post_id")),
            "set_bot_paused": ("Pause" if action.get("paused") else "Resume") + " the main comment-to-DM automation",
            "set_public_replies": ("Enable" if action.get("enabled") else "Disable") + " public Instagram replies",
            "set_dm_mode": "Change account-wide DM mode to " + str(action.get("mode")),
            "set_comment_monitoring": ("Enable" if action.get("enabled") else "Disable") + " comment monitoring",
            "set_auto_replies": ("Enable" if action.get("enabled") else "Disable") + " automatic public replies",
            "campaign_add": "Create campaign " + str(action.get("keyword")) + " with message: " + str(action.get("message")),
            "campaign_update": "Update campaign " + str(action.get("keyword")) + " with message: " + str(action.get("message")),
            "campaign_toggle": ("Enable" if action.get("enabled") else "Disable") + " campaign " + str(action.get("keyword")),
            "campaign_delete": "Delete campaign " + str(action.get("keyword")),
        }
        return {"reply":reply or "I understand. Here's what I'll change:",
                "confirmation_required":True,"ticket":ticket,
                "confirmation_text":descriptions.get(kind,"Run this Mokivo action?") + "? Confirm?"}

    @router.post("/api/jarvis/agent/confirm")
    async def confirm_agent_action(request: Request, _=Depends(require_admin)):
        body = await request.json()
        ticket = str(body.get("ticket") or "")
        pending = pending_agent_actions.pop(ticket, None)
        if not pending or pending["expires"] < time.time():
            raise HTTPException(400, "That confirmation expired. Please ask Jarvis again.")
        a = pending["action"]
        kind = a["type"]
        if kind == "generate_script":
            created = await create_claude_project(a.get("brief"), a.get("language","Hindi"),
                a.get("duration_seconds",30), a.get("tone","natural, engaging"),
                a.get("audience","Indian Instagram viewers"), body.get("reference_images", []),
                {**(body.get("reference_video_meta") or {}), "frames": body.get("reference_video_frames", [])})
            p = created["project"]
            scene_lines = []
            for i, scene in enumerate(p.get("scenes", [])[:8], 1):
                scene_lines.append(str(i) + ". " + str(scene.get("seconds","")) + "s — " +
                                   str(scene.get("visual","")) + "\nVIDEO PROMPT: " +
                                   str(scene.get("video_prompt","")))
            result = ("SCRIPT: " + str(p.get("title") or "Your Reel script") +
                      "\n\nHOOK: " + str(p.get("hook") or "") +
                      "\n\nVOICEOVER:\n" + str(p.get("narration") or "") +
                      "\n\nANIMATED DESIGN SCENES:\n" +
                      "\n\n".join(scene_lines) + "\n\nCAPTION: " +
                      str(p.get("caption") or "") + "\nCTA: " + str(p.get("cta") or ""))
            return {"ok":True,"reply":result,"content_project_id":created["project_id"]}
        if kind == "configure_post_dm_rule":
            db("INSERT INTO post_dm_rules(post_id,trigger_mode,keyword,message,enabled) VALUES(?,?,?,?,?) ON CONFLICT(post_id) DO UPDATE SET trigger_mode=excluded.trigger_mode,keyword=excluded.keyword,message=excluded.message,enabled=excluded.enabled,updated_at=CURRENT_TIMESTAMP",
               (a["post_id"],a["trigger_mode"],a["keyword"],a["message"],1 if a["enabled"] else 0))
            result = "Post-specific comment-to-DM is " + ("on" if a["enabled"] else "off") + "."
        elif kind == "set_post_enabled":
            _, count = db("UPDATE post_controls SET enabled=?,updated_at=CURRENT_TIMESTAMP WHERE post_id=?",(1 if a["enabled"] else 0,a["post_id"]))
            if count == 0: raise HTTPException(404,"That post is no longer in the saved post list.")
            result = "Post automation updated."
        elif kind == "set_bot_paused":
            db("INSERT INTO settings(name,value) VALUES('paused',?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",("1" if a["paused"] else "0",))
            result = "Main comment-to-DM automation " + ("paused" if a["paused"] else "resumed") + "."
        elif kind == "set_public_replies":
            db("INSERT INTO settings(name,value) VALUES('public_replies',?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",("1" if a["enabled"] else "0",))
            result = "Public replies " + ("enabled" if a["enabled"] else "disabled") + "."
        elif kind == "set_dm_mode":
            db("INSERT INTO settings(name,value) VALUES('dm_mode',?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",(a["mode"],))
            result = "Account-wide DM mode updated to " + a["mode"] + "."
        elif kind == "set_comment_monitoring":
            db("INSERT INTO mokivo_comment_settings(name,value) VALUES('comments_enabled',?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",("1" if a["enabled"] else "0",))
            result = "Comment monitoring " + ("enabled" if a["enabled"] else "disabled") + "."
        elif kind == "set_auto_replies":
            db("INSERT INTO mokivo_comment_settings(name,value) VALUES('auto_replies_enabled',?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",("1" if a["enabled"] else "0",))
            result = "Automatic public replies " + ("enabled" if a["enabled"] else "disabled") + "."
        elif kind == "campaign_add":
            db("INSERT INTO campaigns(keyword,message,active) VALUES(?,?,1)",(a["keyword"],a["message"]))
            result = "Campaign " + a["keyword"] + " created."
        elif kind == "campaign_update":
            _, count = db("UPDATE campaigns SET message=? WHERE keyword=?",(a["message"],a["keyword"]))
            if not count: raise HTTPException(404,"Campaign not found.")
            result = "Campaign " + a["keyword"] + " updated."
        elif kind == "campaign_toggle":
            _, count = db("UPDATE campaigns SET active=? WHERE keyword=?",(1 if a["enabled"] else 0,a["keyword"]))
            if not count: raise HTTPException(404,"Campaign not found.")
            result = "Campaign " + a["keyword"] + " updated."
        elif kind == "campaign_delete":
            _, count = db("DELETE FROM campaigns WHERE keyword=?",(a["keyword"],))
            if not count: raise HTTPException(404,"Campaign not found.")
            result = "Campaign " + a["keyword"] + " deleted."
        elif kind in ("list_status","list_posts","list_campaigns"):
            if kind == "list_campaigns":
                rows,_=db("SELECT keyword,active FROM campaigns ORDER BY keyword",fetch=True)
                result="Campaigns: "+(", ".join(str(x[0])+(" (on)" if x[1] else " (off)") for x in rows) if rows else "none configured")
            elif kind == "list_posts":
                rows,_=db("SELECT post_id,caption,enabled FROM post_controls ORDER BY published_at DESC LIMIT 15",fetch=True)
                result="Recent posts: "+("; ".join(str(x[0])+" "+("automation on" if x[2] else "automation off")+" "+str(x[1] or "")[:70] for x in rows) if rows else "none found")
            else:
                rows,_=db("SELECT COUNT(*) FROM ai_reel_memory",fetch=True)
                result="Reels in memory: "+str(rows[0][0] if rows else 0)
        else:
            raise HTTPException(400,"Unsupported Jarvis action.")
        return {"ok":True,"reply":result}

    live_visual_memory_table_ready = False
    def ensure_live_visual_memory_table():
        nonlocal live_visual_memory_table_ready
        if live_visual_memory_table_ready:
            return
        db("CREATE TABLE IF NOT EXISTS mokivo_live_visual_memories (id TEXT PRIMARY KEY, image_base64 TEXT NOT NULL, description TEXT NOT NULL, user_note TEXT NOT NULL DEFAULT '', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        live_visual_memory_table_ready = True
    reference_tickets = {}

    @router.post("/api/jarvis/live-reference-ticket")
    def create_live_reference_ticket(_=Depends(require_admin)):
        prune_ticket_store(reference_tickets, limit=200)
        token = secrets.token_urlsafe(32)
        reference_tickets[token] = time.time() + 14400
        return {"ticket": token, "expires_in": 14400}

    @router.post("/api/jarvis/live-references")
    async def save_live_reference(request: Request):
        auth = request.headers.get("authorization", "")
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
        expires = reference_tickets.pop(token, 0)
        if not token or expires < time.time():
            raise HTTPException(401, "Reference-save approval expired. Start a new Live Watch session.")
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(400, "Send a valid reference payload.")
        image = str(body.get("image_base64") or "")
        description = str(body.get("description") or "").strip()[:800]
        note = str(body.get("user_note") or "").strip()[:300]
        if not image or len(image) > 700000:
            raise HTTPException(413, "The reference image is missing or too large.")
        try:
            raw = base64.b64decode(image, validate=True)
        except Exception:
            raise HTTPException(400, "The reference image is not valid base64.")
        if len(raw) > 512000 or not (raw.startswith(b"\xff\xd8\xff") or raw.startswith(b"\x89PNG")):
            raise HTTPException(400, "Only a small JPEG or PNG reference image is accepted.")
        if not description:
            description = "Visual reference saved during a Jarvis Live Watch session."
        reference_id = secrets.token_urlsafe(12)
        ensure_live_visual_memory_table()
        db("INSERT INTO mokivo_live_visual_memories(id,image_base64,description,user_note) VALUES(?,?,?,?)",
           (reference_id, image, description, note))
        db("DELETE FROM mokivo_live_visual_memories WHERE id NOT IN (SELECT id FROM mokivo_live_visual_memories ORDER BY created_at DESC LIMIT 20)")
        return {"ok": True, "id": reference_id, "message": "Visual reference saved with your approval."}

    @router.get("/api/jarvis/live-references")
    def list_live_references(_=Depends(require_admin)):
        ensure_live_visual_memory_table()
        rows, _ = db("SELECT id,description,user_note,created_at FROM mokivo_live_visual_memories ORDER BY created_at DESC LIMIT 30", fetch=True)
        return {"references":[{"id":str(r[0]),"description":str(r[1] or ""),"user_note":str(r[2] or ""),"created_at":str(r[3] or "")} for r in rows]}

    @router.get("/api/jarvis/live-references/{reference_id}")
    def get_live_reference(reference_id: str, _=Depends(require_admin)):
        ensure_live_visual_memory_table()
        rows, _ = db("SELECT id,image_base64,description,user_note,created_at FROM mokivo_live_visual_memories WHERE id=?", (reference_id,), True)
        if not rows:
            raise HTTPException(404, "Saved visual reference not found.")
        r = rows[0]
        return {"id":str(r[0]),"image_base64":str(r[1]),"description":str(r[2] or ""),"user_note":str(r[3] or ""),"created_at":str(r[4] or "")}

    @router.delete("/api/jarvis/live-references/{reference_id}")
    def delete_live_reference(reference_id: str, _=Depends(require_admin)):
        ensure_live_visual_memory_table()
        _, count = db("DELETE FROM mokivo_live_visual_memories WHERE id=?", (reference_id,))
        if not count:
            raise HTTPException(404, "Saved visual reference not found.")
        return {"ok": True, "deleted": reference_id}

    reel_library_table_ready = False
    def ensure_reel_library_table():
        nonlocal reel_library_table_ready
        if reel_library_table_ready:
            return
        db("CREATE TABLE IF NOT EXISTS mokivo_reel_learning_library (id TEXT PRIMARY KEY, title TEXT NOT NULL, source_url TEXT NOT NULL DEFAULT '', analysis_json TEXT NOT NULL, user_note TEXT NOT NULL DEFAULT '', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        reel_library_table_ready = True

    live_watch_tables_ready = False
    def ensure_live_watch_tables():
        nonlocal live_watch_tables_ready
        if live_watch_tables_ready:
            return
        pk = "BIGSERIAL" if bool(os.getenv("DATABASE_URL", "").strip()) else "INTEGER"
        db("CREATE TABLE IF NOT EXISTS mokivo_live_watch_sessions (id TEXT PRIMARY KEY, token_hash TEXT NOT NULL, expires_at REAL NOT NULL, active INTEGER NOT NULL DEFAULT 1, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        db("CREATE TABLE IF NOT EXISTS mokivo_live_watch_frames (id " + pk + " PRIMARY KEY, session_id TEXT NOT NULL, image_base64 TEXT NOT NULL, captured_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
        live_watch_tables_ready = True

    def live_watch_token(request):
        auth = request.headers.get("authorization", "")
        return auth[7:].strip() if auth.lower().startswith("bearer ") else ""

    def find_live_watch_session(token):
        if not token:
            return None
        ensure_live_watch_tables()
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        rows, _ = db("SELECT id,expires_at,active FROM mokivo_live_watch_sessions WHERE token_hash=?", (digest,), True)
        if not rows or not rows[0][2] or float(rows[0][1] or 0) < time.time():
            return None
        return str(rows[0][0])

    @router.post("/api/jarvis/live-watch/start")
    def start_android_live_watch(_=Depends(require_admin)):
        ensure_live_watch_tables()
        session_id = secrets.token_urlsafe(12)
        token = secrets.token_urlsafe(32)
        db("INSERT INTO mokivo_live_watch_sessions(id,token_hash,expires_at,active) VALUES(?,?,?,1)",
           (session_id, hashlib.sha256(token.encode("utf-8")).hexdigest(), time.time()+4*3600))
        return {"session_id":session_id,"ticket":token,"expires_in":14400,"upload_interval_seconds":2}

    @router.post("/api/jarvis/live-watch/frame")
    async def upload_android_live_watch_frame(request: Request):
        token = live_watch_token(request)
        session_id = find_live_watch_session(token)
        if not session_id:
            raise HTTPException(401,"Live Watch session expired. Start a new session from the companion app.")
        raw = await request.body()
        if not raw or len(raw) > 512000:
            raise HTTPException(413,"Live Watch frames must be JPEG images under 500 KB.")
        if not raw.startswith(b"\\xff\\xd8\\xff"):
            raise HTTPException(400,"Live Watch accepts JPEG frames only.")
        encoded = base64.b64encode(raw).decode("ascii")
        db("INSERT INTO mokivo_live_watch_frames(session_id,image_base64) VALUES(?,?)",(session_id,encoded))
        db("DELETE FROM mokivo_live_watch_frames WHERE session_id=? AND id NOT IN (SELECT id FROM mokivo_live_watch_frames WHERE session_id=? ORDER BY id DESC LIMIT 8)",(session_id,session_id))
        return {"ok":True,"saved":True}

    @router.get("/api/jarvis/live-watch/latest")
    def latest_android_live_watch_frames(_=Depends(require_admin)):
        ensure_live_watch_tables()
        rows, _ = db("SELECT id FROM mokivo_live_watch_sessions WHERE active=1 AND expires_at>? ORDER BY created_at DESC LIMIT 1",(time.time(),),True)
        if not rows:
            return {"active":False,"frames":[]}
        session_id = str(rows[0][0])
        frames, _ = db("SELECT image_base64,captured_at FROM mokivo_live_watch_frames WHERE session_id=? ORDER BY id ASC",(session_id,),True)
        return {"active":True,"frames":[{"name":"Android Live Watch frame "+str(i+1),"mime":"image/jpeg","timestamp_seconds":i*2,"data":"data:image/jpeg;base64,"+str(row[0]),"captured_at":str(row[1] or "")} for i,row in enumerate(frames)]}

    @router.post("/api/jarvis/live-watch/stop-current")
    def stop_current_android_live_watch(_=Depends(require_admin)):
        ensure_live_watch_tables()
        rows, _ = db("SELECT id FROM mokivo_live_watch_sessions WHERE active=1 ORDER BY created_at DESC LIMIT 1", fetch=True)
        if rows:
            db("UPDATE mokivo_live_watch_sessions SET active=0 WHERE id=?", (str(rows[0][0]),))
        return {"ok":True,"stopped":bool(rows)}

    @router.post("/api/jarvis/live-watch/stop")
    async def stop_android_live_watch(request: Request):
        token = live_watch_token(request)
        session_id = find_live_watch_session(token)
        if not session_id:
            return {"ok":True,"stopped":True}
        db("UPDATE mokivo_live_watch_sessions SET active=0 WHERE id=?",(session_id,))
        return {"ok":True,"stopped":True}

    @router.post("/api/jarvis/live-watch/study")
    async def study_current_live_watch_reel(request: Request, _=Depends(require_admin)):
        ensure_live_watch_tables()
        ensure_reel_library_table()
        body = await request.json()
        save_to_library = bool(body.get("save_to_library", False))
        note = str(body.get("user_note") or "").strip()[:300]
        sessions, _ = db("SELECT id FROM mokivo_live_watch_sessions WHERE active=1 AND expires_at>? ORDER BY created_at DESC LIMIT 1",(time.time(),),True)
        if not sessions:
            raise HTTPException(409,"No Android Live Watch session is active. Start screen sharing in the companion app first.")
        frames, _ = db("SELECT image_base64 FROM mokivo_live_watch_frames WHERE session_id=? ORDER BY id ASC",(str(sessions[0][0]),),True)
        if not frames:
            raise HTTPException(409,"Jarvis has not received any screen frames yet. Keep Instagram open for a few seconds.")
        image_parts = [{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+str(row[0])}} for row in frames[-8:]]
        api_key = os.getenv("OPENROUTER_API_KEY","").strip()
        if not api_key:
            raise HTTPException(503,"Reel analysis needs OPENROUTER_API_KEY on the test service.")
        prompt = {"task":"Study the currently screen-shared Instagram Reel from ordered visual frames. Extract visible hook, visual storytelling, pacing, edits, transitions, typography, captions, CTA, why it works and reusable abstract patterns. Do not infer spoken audio or claim unseen engagement metrics.","user_request":note,"return_json_schema":{"title":"short title","hook":"visible opening hook or not visible","hook_type":"type","format":"format and story structure","pacing":"tempo and evidence","editing_style":"visual/editing language","transitions":"observed transitions","caption_style":"on-screen text treatment","audio_notes":"visual-only; spoken audio not analysed","cta":"visible CTA or not observed","audience":"estimated audience","why_it_works":"short reasoning","reusable_pattern":"abstract reusable pattern, not a copy","adaptation_ideas":["3 original adaptations"]}}
        try:
            async with httpx.AsyncClient(timeout=55) as client:
                response = await client.post("https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization":"Bearer "+api_key,"Content-Type":"application/json","X-Title":"Mokivo Live Watch"},
                    json={"model":"anthropic/claude-sonnet-5.6","messages":[
                        {"role":"system","content":"You are Mokivo's visual Reel analyst. Analyse only visible evidence. Never invent dialogue, audio, metrics or creator intent. Return valid JSON only. Extract transferable creative principles and do not copy source content."},
                        {"role":"user","content":[{"type":"text","text":json.dumps(prompt,ensure_ascii=False)}]+image_parts}
                    ],"temperature":0.25,"max_tokens":1500})
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"]
            if isinstance(raw,list):
                raw = "".join(str(x.get("text","")) for x in raw if isinstance(x,dict))
            raw = str(raw).strip()
            if raw.startswith("```"):
                raw = raw.split("\\n",1)[1].rsplit("```",1)[0].strip()
            analysis = json.loads(raw)
            if not isinstance(analysis,dict):
                raise ValueError("Invalid analysis")
        except Exception as exc:
            if isinstance(exc,HTTPException):
                raise
            raise HTTPException(502,"Live Watch Reel analysis failed: "+type(exc).__name__)
        reel_id = None
        if save_to_library:
            reel_id = secrets.token_urlsafe(12)
            title = str(analysis.get("title") or "Live Watch Reel")[:180]
            db("INSERT INTO mokivo_reel_learning_library(id,title,source_url,analysis_json,user_note) VALUES(?,?,?,?,?)",
               (reel_id,title,"",json.dumps(analysis,ensure_ascii=False),note))
        summary = "Hook: "+str(analysis.get("hook") or "Not clearly visible")+". Format: "+str(analysis.get("format") or "Not identified")+". Pacing: "+str(analysis.get("pacing") or "Not identified")+". Reusable pattern: "+str(analysis.get("reusable_pattern") or "No clear pattern identified")+"."
        return {"ok":True,"saved":bool(save_to_library),"id":reel_id,"analysis":analysis,"summary":summary}

    @router.post("/api/jarvis/reel-library")
    async def save_reel_learning(request: Request, _=Depends(require_admin)):
        body = await request.json()
        frames = body.get("frames") if isinstance(body.get("frames"), list) else []
        frames = frames[:8]
        if not frames:
            raise HTTPException(400, "Add a Reel video first so Jarvis can sample its frames.")
        if any(not isinstance(frame, dict) for frame in frames):
            raise HTTPException(400, "The Reel frames are not valid.")
        note = str(body.get("user_note") or "").strip()[:300]
        source_url = str(body.get("source_url") or "").strip()[:500]
        if source_url and not source_url.startswith(("https://www.instagram.com/", "https://instagram.com/")):
            raise HTTPException(400, "Use an Instagram Reel URL beginning with https://instagram.com/ or https://www.instagram.com/.")
        image_parts = []
        for frame in frames:
            data_url = str(frame.get("data") or "")
            if not data_url.startswith("data:image/jpeg;base64,") or len(data_url) > 2_000_000:
                raise HTTPException(400, "A sampled frame is invalid or too large.")
            image_parts.append({"type":"image_url","image_url":{"url":data_url}})
        api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        if not api_key:
            raise HTTPException(503, "Reel learning needs OPENROUTER_API_KEY on the test service.")
        duration = body.get("duration_seconds")
        analysis_prompt = {
            "task":"Analyse the sampled frames from one Instagram Reel and extract reusable creative patterns. This is visual-only analysis: do not invent spoken audio or transcript.",
            "duration_seconds":duration,
            "creator_note":note,
            "return_json_schema":{
                "title":"short descriptive title",
                "hook":"visible opening hook or on-screen opening text; say not visible if unavailable",
                "hook_type":"curiosity, question, reveal, emotional, direct, visual, or other",
                "format":"content format and narrative structure",
                "pacing":"slow, medium, fast, or mixed, with evidence",
                "editing_style":"cut rhythm, framing and visual treatment",
                "transitions":"observed transition types or none apparent",
                "caption_style":"visible on-screen text and typography style",
                "audio_notes":"visual-only; do not infer audio",
                "cta":"visible CTA or not observed",
                "audience":"likely intended audience, framed as an estimate",
                "why_it_works":"brief creative reasoning",
                "reusable_pattern":"abstract pattern that can be adapted without copying",
                "adaptation_ideas":["3 original ways to adapt the pattern"]
            }
        }
        try:
            async with httpx.AsyncClient(timeout=55) as client:
                response = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization":"Bearer "+api_key,"Content-Type":"application/json","X-Title":"Mokivo Reel Learning"},
                    json={"model":"anthropic/claude-sonnet-5.6","messages":[
                        {"role":"system","content":"You are Mokivo's Reel creative analyst. Extract reusable creative principles, not copies. Analyse only what is visible in the provided sampled frames. Never hallucinate speech, sound, engagement metrics or creator intent. Return ONLY valid JSON."},
                        {"role":"user","content":[{"type":"text","text":json.dumps(analysis_prompt,ensure_ascii=False)}]+image_parts}
                    ],"temperature":0.25,"max_tokens":1600}
                )
            response.raise_for_status()
            raw = response.json()["choices"][0]["message"]["content"]
            if isinstance(raw,list):
                raw = "".join(str(x.get("text","")) for x in raw if isinstance(x,dict))
            raw = str(raw).strip()
            if raw.startswith("```"):
                raw = raw.split("\n",1)[1].rsplit("```",1)[0].strip()
            analysis = json.loads(raw)
            if not isinstance(analysis,dict):
                raise ValueError("The AI returned an invalid analysis.")
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(502,"Reel analysis failed: "+type(exc).__name__)
        reel_id = secrets.token_urlsafe(12)
        title = str(analysis.get("title") or body.get("title") or "Learned Reel")[:180]
        ensure_reel_library_table()
        db("INSERT INTO mokivo_reel_learning_library(id,title,source_url,analysis_json,user_note) VALUES(?,?,?,?,?)",
           (reel_id,title,source_url,json.dumps(analysis,ensure_ascii=False),note))
        return {"ok":True,"id":reel_id,"title":title,"analysis":analysis,"message":"Reel creative patterns saved to Jarvis AI memory."}

    @router.get("/api/jarvis/reel-library")
    def list_reel_learning(_=Depends(require_admin)):
        ensure_reel_library_table()
        rows,_ = db("SELECT id,title,source_url,analysis_json,user_note,created_at FROM mokivo_reel_learning_library ORDER BY created_at DESC LIMIT 50",fetch=True)
        items=[]
        for row in rows:
            try: analysis=json.loads(row[3] or "{}")
            except Exception: analysis={}
            items.append({"id":str(row[0]),"title":str(row[1] or ""),"source_url":str(row[2] or ""),"analysis":analysis,"user_note":str(row[4] or ""),"created_at":str(row[5] or "")})
        return {"reels":items}

    @router.delete("/api/jarvis/reel-library/{reel_id}")
    def delete_reel_learning(reel_id: str, _=Depends(require_admin)):
        ensure_reel_library_table()
        _,count=db("DELETE FROM mokivo_reel_learning_library WHERE id=?",(reel_id,))
        if not count:
            raise HTTPException(404,"Learned Reel not found.")
        return {"ok":True,"deleted":reel_id}

    voice_tickets = {}
    @router.post("/api/jarvis/voice-ticket")
    def create_voice_ticket(_=Depends(require_admin)):
        if not os.getenv("GEMINI_API_KEY", "").strip():
            raise HTTPException(503, "Gemini voice is not configured yet. Add GEMINI_API_KEY to the test service environment.")
        prune_ticket_store(voice_tickets, limit=200)
        token = secrets.token_urlsafe(32)
        voice_tickets[token] = time.time() + 180
        return {"ticket": token, "expires_in": 180}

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
                    try:
                        while True:
                            message = await websocket.receive_text()
                            await upstream.send(message)
                    except WebSocketDisconnect:
                        return
                async def gemini_to_client():
                    try:
                        async for message in upstream:
                            await websocket.send_text(message if isinstance(message, str) else message.decode("utf-8"))
                    except websockets.exceptions.ConnectionClosed as exc:
                        close_code = getattr(exc, "code", None)
                        close_reason = getattr(exc, "reason", "")
                        retryable = close_code not in (1007, 1008, 1009)
                        print(f"[jarvis-gemini-live] upstream closed code={close_code} retryable={retryable} reason={str(close_reason)[:200]}", flush=True)
                        try:
                            await websocket.send_json({"error":{"message":"Gemini Live closed the upstream connection: " + str(exc)[:300], "retryable": retryable}})
                        except Exception:
                            pass
                    finally:
                        # Close the browser socket too; the client can then resume its Live session.
                        try:
                            await websocket.close(code=1012, reason="Gemini Live connection ended; reconnect")
                        except Exception:
                            pass
                async def browser_keepalive():
                    while True:
                        await asyncio.sleep(20)
                        await websocket.send_json({"keepalive": True})
                tasks = [asyncio.create_task(client_to_gemini()), asyncio.create_task(gemini_to_client()), asyncio.create_task(browser_keepalive())]
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in pending:
                    task.cancel()
                await asyncio.gather(*done, *pending, return_exceptions=True)
        except (WebSocketDisconnect, websockets.exceptions.ConnectionClosed):
            pass
        except Exception as exc:
            print(f"[jarvis-gemini-live] upstream failure: {type(exc).__name__}: {str(exc)[:400]}", flush=True)
            try:
                await websocket.send_json({"error":{"message":"Gemini Live connection failed: " + type(exc).__name__}})
                await websocket.close(code=1011, reason="Gemini Live connection failed.")
            except Exception:
                pass

    app.include_router(router)
