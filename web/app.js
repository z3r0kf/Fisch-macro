const DESIGN_W=1672, DESIGN_H=941;
const root=document.getElementById("scale-root");
function fit(){const s=Math.min(innerWidth/DESIGN_W,innerHeight/DESIGN_H);root.style.transform=`scale(${s})`;root.style.left=`${(innerWidth-DESIGN_W*s)/2}px`;root.style.top=`${(innerHeight-DESIGN_H*s)/2}px`;}
addEventListener("resize",fit);fit();
const $=id=>document.getElementById(id);
let currentState=null,toastTimer=null;
function toast(message){const el=$("toast");el.textContent=message;el.classList.add("show");clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove("show"),3200);}
function callApi(name,...args){if(!window.pywebview?.api?.[name]){toast("Desktop bridge is not ready yet.");return Promise.resolve(null)}return window.pywebview.api[name](...args).then(result=>{if(result?.ok===false)toast(result.error||"Action could not be completed.");return result;}).catch(e=>{toast(e.message||"Action failed.");return null;});}
function setPage(page){document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.page===page));if(page!=="dashboard")toast(page==="fishing"?"Auto Fishing controls are being connected in the next build step.":`${page[0].toUpperCase()+page.slice(1)} page is scheduled for build step 2.`);}
document.querySelectorAll("[data-page]").forEach(b=>b.addEventListener("click",()=>setPage(b.dataset.page)));
$("start-fishing").addEventListener("click",async()=>{const r=await callApi("start_fishing");if(r?.ok)toast("Start request sent. Complete the calibration and focus prompts if shown.");});
$("stop-fishing").addEventListener("click",async()=>{const r=await callApi("stop_fishing");if(r?.ok)toast("Fishing stopped; owned inputs have been released.");});
$("connection").addEventListener("click",async()=>{const r=await callApi("rescan_roblox");if(r?.found){$("connection").innerHTML='<span class="dot green"></span><span>Connected</span><b>⌄</b>';toast("Roblox window detected.");}else{$("connection").innerHTML='<span class="dot red"></span><span>Not Found</span><b>⌄</b>';toast("Roblox Player window was not found.");}});
$("fisch-button").addEventListener("click",()=>callApi("focus_roblox"));
$("updates-button").addEventListener("click",async()=>{const r=await callApi("check_updates");if(r?.ok)$("version-status").textContent="Update check complete";});
$("minimise").addEventListener("click",()=>callApi("minimize"));
$("maximise").addEventListener("click",()=>callApi("toggle_maximize"));
$("close").addEventListener("click",()=>callApi("close"));
document.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>{const a=b.dataset.action;if(a==="settings")setPage("settings");else if(a==="logs")setPage("logs");else if(a==="calibrate")callApi("open_calibration");else toast("Detector checks will only pass when the corresponding live screen signals are verified.");}));
$("test-detectors").addEventListener("click",()=>toast("Detector checks are not connected yet. No detector is being reported as passed."));
$("rod-select-button").addEventListener("click",()=>setPage("rods"));
$("discord-button").addEventListener("click",()=>callApi("open_discord"));
document.querySelectorAll(".switch-list input").forEach(input=>{
 input.addEventListener("change",async()=>{const key=input.id==="auto-reel"?"auto_reel":input.id==="auto-shake"?"auto_shake":null;if(!key){input.checked=false;toast("This automation is not connected yet.");return;}const r=await callApi("set_automation",key,input.checked);if(!r?.ok)input.checked=!input.checked;});
});
function fmt(sec){sec=Math.max(0,Math.floor(sec));return [Math.floor(sec/3600),Math.floor(sec%3600/60),sec%60].map(v=>String(v).padStart(2,"0")).join(":");}
function relativeTime(iso){const t=Date.parse(iso);if(!Number.isFinite(t))return "Recently";const m=Math.max(0,Math.floor((Date.now()-t)/60000));return m<1?"Just now":m<60?m+"m ago":m<1440?Math.floor(m/60)+"h ago":Math.floor(m/1440)+"d ago";}
function applyState(payload){if(!payload?.ok||!payload.value)return;const s=payload.value;currentState=s;$("fish-count").textContent=String(s.catches??0);
 if(s.preview){$("preview-image").src=s.preview;$("preview-image").classList.add("visible");$("preview-placeholder").style.display="none";}else{$("preview-image").classList.remove("visible");$("preview-placeholder").style.display="block";}$("session-time").textContent=fmt(s.sessionSeconds||0);$("rank-level").textContent=`Level ${Math.floor((s.lifetimeCatches||0)/100)+1}`;$("success-rate").textContent=(Number(s.successRate||0)).toFixed(0)+"%";$("start-fishing").disabled=!!s.fishing;$("stop-fishing").disabled=!s.fishing;$("fishing-state").innerHTML=`<i></i> ${s.fishing?s.status:(s.monitoring?"Monitoring":"Idle")}`;$("detector-live").innerHTML=`<i class="dot ${s.monitoring?"green":"grey"}"></i> ${s.monitoring?"Capture Active":"Detectors Idle"}`;$("detector-summary").textContent="Check Setup";$("footer-status").textContent=s.fishing?"Auto Fishing is running":s.monitoring?"Screen capture is active":"Zero Client is ready!";$("performance-status").textContent=s.monitoring?"Screen capture active":"Waiting for capture";$("start-hint").textContent=s.fishing?"Fishing engine is active.":s.captureReady?"Capture is ready; rod calibration is still required.":"Start requires a visible capture and completed rod calibration.";const activity=$("activity-list");const events=s.recentOutcomes||[];activity.innerHTML=events.map(ev=>{const caught=ev.outcome==="caught";return '<div class="activity-row"><i class="dot '+(caught?'green':'red')+'"></i><span>'+(caught?'Fish caught':'Fish lost')+'</span><small>'+relativeTime(ev.timestamp)+'</small></div>';}).join("");$("activity-empty").style.display=events.length?"none":"block";const roblox=$("connection");if(s.robloxFound){roblox.innerHTML='<span class="dot green"></span><span>Connected</span><b>⌄</b>';}else{roblox.innerHTML='<span class="dot red"></span><span>Not Found</span><b>⌄</b>';}}
async function refresh(){if(!window.pywebview?.api)return;const result=await callApi("get_state");applyState(result);}
window.addEventListener("pywebviewready",()=>{refresh();setInterval(refresh,1200);});
document.addEventListener("keydown",e=>{if(e.key==="F6"){e.preventDefault();callApi("start_fishing");}if(e.key==="F7"){e.preventDefault();callApi("stop_fishing");}});
let dragOrigin=null;
$("titlebar").addEventListener("pointerdown",e=>{if(e.target.closest("button"))return;dragOrigin={x:e.screenX,y:e.screenY,wx:window.screenX,wy:window.screenY};$("titlebar").setPointerCapture?.(e.pointerId);});
$("titlebar").addEventListener("pointermove",e=>{if(!dragOrigin||!(e.buttons&1))return;callApi("move_window",dragOrigin.wx+(e.screenX-dragOrigin.x),dragOrigin.wy+(e.screenY-dragOrigin.y));});
$("titlebar").addEventListener("pointerup",()=>{dragOrigin=null;});
