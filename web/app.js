const DESIGN_W=1672, DESIGN_H=941;
const root=document.getElementById("scale-root");
function fit(){const s=Math.min(innerWidth/DESIGN_W,innerHeight/DESIGN_H);root.style.transform=`scale(${s})`;root.style.left=`${(innerWidth-DESIGN_W*s)/2}px`;root.style.top=`${(innerHeight-DESIGN_H*s)/2}px`;}
addEventListener("resize",fit);fit();
const $=id=>document.getElementById(id);
let currentState=null,workspace=null,toastTimer=null,currentPage="dashboard";
function toast(message){const el=$("toast");el.textContent=message;el.classList.add("show");clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove("show"),3200);}
function callApi(name,...args){if(!window.pywebview?.api?.[name]){toast("Desktop bridge is not ready yet.");return Promise.resolve(null)}return window.pywebview.api[name](...args).then(result=>{if(result?.ok===false)toast(result.error||"Action could not be completed.");return result;}).catch(e=>{toast(e.message||"Action failed.");return null;});}
function esc(v){return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function setPage(page){
 currentPage=page;document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.page===page));
 const dash=$("dashboard-page"),view=$("page-view");dash.hidden=page!=="dashboard";view.hidden=page==="dashboard";
 if(page!=="dashboard")renderPage(page);
}
document.querySelectorAll("[data-page]").forEach(b=>b.addEventListener("click",()=>setPage(b.dataset.page)));
$("start-fishing").addEventListener("click",async()=>{const r=await callApi("start_fishing");if(r?.ok)toast("Start request sent. Follow any readiness or calibration prompt.");});
$("stop-fishing").addEventListener("click",async()=>{const r=await callApi("stop_fishing");if(r?.ok)toast("Fishing stopped; owned inputs have been released.");});
$("connection").addEventListener("click",async()=>{const r=await callApi("rescan_roblox");if(r?.found){$("connection").innerHTML='<span class="dot green"></span><span>Connected</span><b>⌄</b>';toast("Roblox window detected.");}else{$("connection").innerHTML='<span class="dot red"></span><span>Not Found</span><b>⌄</b>';toast("Roblox Player window was not found.");}});
$("fisch-button").addEventListener("click",()=>callApi("focus_roblox"));
$("updates-button").addEventListener("click",async()=>{const r=await callApi("check_updates");if(r?.ok){$("version-status").textContent="Latest: "+r.value.tag;$("version-status").title=r.value.url;toast("Latest release checked: "+r.value.tag);}else{$("version-status").textContent="Update check failed";}});
$("minimise").addEventListener("click",()=>callApi("minimize"));
$("maximise").addEventListener("click",()=>callApi("toggle_maximize"));
$("close").addEventListener("click",()=>callApi("close"));
document.querySelectorAll("[data-action]").forEach(b=>b.addEventListener("click",()=>{const a=b.dataset.action;if(a==="settings")setPage("settings");else if(a==="logs")setPage("logs");else if(a==="calibrate")openCalibration();else if(a==="test")runDetectorTest();}));
$("test-detectors").addEventListener("click",runDetectorTest);
async function runDetectorTest(){const r=await callApi("test_detectors");if(r?.ok){const c=r.value?.checks||{};toast("Read-only replay: "+Object.entries(c).map(([k,v])=>k+" "+(v===null?"not required":v?"detected":"not detected")).join(" · "));}}
function renderRodSelect(){
 const select=$("rod-select");if(!select||!workspace)return;
 const profiles=workspace.profiles||[],signature=profiles.map(p=>p.name).join("|")+"::"+workspace.activeRod;
 if(select.dataset.signature===signature)return;
 select.dataset.signature=signature;
 select.innerHTML=profiles.length?profiles.map(p=>'<option value="'+esc(p.name)+'">'+esc(p.name)+'</option>').join(""):'<option value="">No saved profiles</option>';
 select.disabled=!profiles.length;
 select.value=workspace.activeRod||profiles[0]?.name||"";
}
$("rod-select").addEventListener("change",async()=>{const name=$("rod-select").value;if(!name)return;const r=await callApi("select_rod_profile",name);if(r?.ok){workspace.activeRod=name;renderRodSelect();toast("Active rod profile changed.");}else renderRodSelect();});
$("discord-button").addEventListener("click",()=>callApi("open_discord"));
["auto-reel","auto-cast","auto-shake"].forEach(id=>$(id).addEventListener("change",async()=>{const key=id==="auto-reel"?"auto_reel":id==="auto-shake"?"auto_shake":"perfect_cast";const r=await callApi("set_automation",key,$(id).checked);if(!r?.ok)$(id).checked=!$(id).checked;else if(workspace){workspace.automations[key]=$(id).checked;updateAutomationBadge();toast("Automation preference saved.");}}));
function fmt(sec){sec=Math.max(0,Math.floor(sec));return [Math.floor(sec/3600),Math.floor(sec%3600/60),sec%60].map(v=>String(v).padStart(2,"0")).join(":");}
function relativeTime(iso){const t=Date.parse(iso);if(!Number.isFinite(t))return "Recently";const m=Math.max(0,Math.floor((Date.now()-t)/60000));return m<1?"Just now":m<60?m+"m ago":m<1440?Math.floor(m/60)+"h ago":Math.floor(m/1440)+"d ago";}
function applyState(payload){if(!payload?.ok||!payload.value)return;const s=payload.value;currentState=s;$("fish-count").textContent=String(s.catches??0);
 if(s.preview){$("preview-image").src=s.preview;$("preview-image").classList.add("visible");$("preview-placeholder").style.display="none";}else{$("preview-image").classList.remove("visible");$("preview-placeholder").style.display="block";}
 $("session-time").textContent=s.sessionSeconds==null?"--:--:--":fmt(s.sessionSeconds);$("rank-level").textContent=`Level ${Math.floor((s.lifetimeCatches||0)/100)+1}`;$("success-rate").textContent=(Number(s.successRate||0)).toFixed(0)+"%";$("start-fishing").disabled=!!s.fishing;$("stop-fishing").disabled=!s.fishing;
 $("fishing-state").innerHTML=`<i></i> ${s.fishing?s.status:(s.monitoring?"Monitoring":"Idle")}`;$("detector-live").innerHTML=`<i class="dot ${s.monitoring?"green":"grey"}"></i> ${s.monitoring?"Capture Active":"Detectors Idle"}`;$("detector-summary").textContent="Check Setup";
 $("footer-status").textContent=s.fishing?"Auto Fishing is running":s.monitoring?"Screen capture is active":"Zero Client is ready!";$("performance-status").textContent=s.monitoring?"Screen capture active":"Waiting for capture";$("start-hint").textContent=s.fishing?"Fishing engine is active.":s.captureReady?"Capture is ready; rod calibration is still required.":"Start requires a visible capture and completed rod calibration.";
 const activity=$("activity-list"),events=s.recentOutcomes||[];activity.innerHTML=events.map(ev=>{const caught=ev.outcome==="caught";return '<div class="activity-row"><i class="dot '+(caught?'green':'red')+'"></i><span>'+(caught?'Fish caught':'Fish lost')+'</span><small>'+relativeTime(ev.timestamp)+'</small></div>';}).join("");$("activity-empty").style.display=events.length?"none":"block";
 const roblox=$("connection");if(s.robloxFound){roblox.innerHTML='<span class="dot green"></span><span>Connected</span><b>⌄</b>';}else{roblox.innerHTML='<span class="dot red"></span><span>Not Found</span><b>⌄</b>';}
 $("auto-reel").checked=!!s.autoReel;$("auto-shake").checked=!!s.autoShake;
 if(workspace){$("auto-cast").checked=!!s.autoCast;$("auto-catch").checked=true;updateAutomationBadge();}
}
async function refresh(){if(!window.pywebview?.api)return;const [state,data]=await Promise.all([callApi("get_state"),callApi("get_workspace_data")]);applyState(state);if(data?.ok){workspace=data.value;renderRodSelect();if(currentPage!=="dashboard" && $("page-view").dataset.renderedPage!==currentPage)renderPage(currentPage);$("welcome-username").textContent=workspace.settings?.username||"Z3R0F";updateAutomationBadge();}}
window.addEventListener("pywebviewready",()=>{refresh();setInterval(refresh,1500);});
document.addEventListener("keydown",e=>{if(e.key==="F6"){e.preventDefault();callApi("start_fishing");}if(e.key==="F7"){e.preventDefault();callApi("stop_fishing");}});
let dragOrigin=null;$("titlebar").addEventListener("pointerdown",e=>{if(e.target.closest("button"))return;dragOrigin={x:e.screenX,y:e.screenY,wx:window.screenX,wy:window.screenY};$("titlebar").setPointerCapture?.(e.pointerId);});
$("titlebar").addEventListener("pointermove",e=>{if(!dragOrigin||!(e.buttons&1))return;callApi("move_window",dragOrigin.wx+(e.screenX-dragOrigin.x),dragOrigin.wy+(e.screenY-dragOrigin.y));});$("titlebar").addEventListener("pointerup",()=>{dragOrigin=null;});

function pageHeader(title,sub){return `<div class="page-heading"><div><h2>${title}</h2><p>${sub}</p></div></div>`;}
function card(title,body,extra=""){return `<article class="workspace-card ${extra}"><h3>${title}</h3>${body}</article>`;}
function settingRow(label,desc,control){return `<div class="setting-row"><div><strong>${label}</strong><small>${desc}</small></div>${control}</div>`;}
function updateAutomationBadge(){if(!workspace)return;const a=workspace.automations||{};const count=["auto_reel","perfect_cast","auto_shake","auto_equip_rod"].filter(k=>a[k]).length;$("automation-count").textContent=count;}
function renderPage(page){
 if(!workspace){$("page-view").innerHTML=pageHeader("Loading…","Reading your saved Zero Client data.");return;}
 const a=workspace.automations||{},s=workspace.settings||{},k=workspace.keybinds||{};
 let html="";
 if(page==="fishing"){
  html=pageHeader("Auto Fishing","Configure the standard fishing loop. Settings persist locally; game timing still requires calibration and live testing.")+
  `<div class="workspace-grid two">${card("Fishing controls",`<div class="page-actions"><button class="primary" id="page-start">Start Fishing</button><button class="secondary" id="page-stop">Stop Fishing</button><button class="secondary" id="page-calibrate">Open calibration</button></div><p class="muted-note">F6 starts/stops the current workflow. F7 is the emergency stop. Automation will refuse to arm without the calibrated visible-screen signals.</p>`)}${card("Current runtime",`<div class="big-stat">${currentState?.fishing?"Running":"Stopped"}</div><p class="muted-note">Capture: ${currentState?.monitoring?"active":"idle"} · Roblox: ${currentState?.robloxFound?"detected":"not detected"}</p>`)}</div>
  <div class="workspace-grid two">${card("Cast charge safety timeout",`<div class="range-row"><input type="range" min="250" max="10000" step="50" id="cast_hold_ms" value="${Number(s.cast_hold_ms??4000)}"><output>${Number(s.cast_hold_ms??4000)} ms</output></div><small>Applied to the guarded cast-charge controller as its maximum hold timeout. Live timing must be validated in Roblox.</small>`)}${card("Shake prompt confirmation window",`<div class="range-row"><input type="range" min="50" max="1500" step="50" id="shake_delay_ms" value="${Number(s.shake_delay_ms??150)}"><output>${Number(s.shake_delay_ms??150)} ms</output></div><small>Converted into stable visible frames (50 ms per frame) for shake-prompt confirmation.</small>`)}</div>
  <div class="workspace-grid two">${card("Reel sensitivity",`<div class="range-row"><input type="range" min="1" max="100" id="reel_sensitivity" value="${Number(s.reel_sensitivity??70)}"><output>${Number(s.reel_sensitivity??70)}</output></div><small>Applied to the reel controller confidence threshold. Lower values are more permissive; higher values are stricter.</small>`)}${card("Colour tolerance",`<div class="range-row"><input type="range" min="0" max="90" step="1" id="colour_tolerance" value="${Number(s.colour_tolerance??0)}"><output>${Number(s.colour_tolerance??0)}°</output></div><small>Widens calibrated HSV hue bands on both sides. Start at 0 and increase only if replay tests show missed colours.</small>`)}${card("Reel response timeout",`<div class="range-row"><input type="range" min="100" max="1500" step="25" id="reel_response_timeout_ms" value="${Number(s.reel_response_timeout_ms??350)}"><output>${Number(s.reel_response_timeout_ms??350)} ms</output></div><small>Time without measurable reel-bar response before inputs are released and automation stops.</small>`)}${card("Delay after successful catch",`<div class="range-row"><input type="range" min="0" max="10000" step="100" id="post_catch_delay_ms" value="${Number(s.post_catch_delay_ms??1000)}"><output>${Number(s.post_catch_delay_ms??1000)} ms</output></div><small>Waits after a confirmed catch result clears before the next cast.</small>`)}${card("Failure recovery delay",`<div class="range-row"><input type="range" min="100" max="5000" step="50" id="delay_between_casts_ms" value="${Number(s.delay_between_casts_ms??1000)}"><output>${Number(s.delay_between_casts_ms??1000)} ms</output></div><small>Applied only after a confirmed failure and cleared game UI.</small>`)}</div>`;
 } else if(page==="automations"){
  const rows=[
   ["auto_reel","Auto Reel","Uses the calibrated reel controller during the standard minigame.",true],
   ["perfect_cast","Auto Cast / Perfect Cast","Uses the guarded cast-charge controller. This is the engine's existing Perfect Cast preference.",true],
   ["auto_shake","Auto Shake","Responds to calibrated visible shake prompts.",true],
   ["auto_equip_rod","Auto Equip Rod","Presses the configured hotbar key immediately before starting, only while Roblox is foreground.",true],
  ];
  html=pageHeader("Automations","Switches are saved to your local feature settings. Input features remain guarded by Roblox focus and calibration.")+
  card("Fishing automations",rows.map(([key,title,desc,enabled])=>settingRow(title,desc,`<label class="toggle"><input type="checkbox" data-automation="${key}" ${a[key]?"checked":""}><span></span></label>`)).join(""))+
  card("Outcome detection",`<div class="status-line"><span class="status-dot green"></span><strong>Auto Catch result detection is part of the guarded fishing engine</strong></div><p class="muted-note">Caught/lost outcomes are only recorded after explicit calibrated result-screen confirmation. This detector is not presented as a switch because disabling it would undermine verified result handling.</p>`)+
  card("Auto Equip Rod key",`<div class="inline-control"><input id="rod-hotbar-key" maxlength="8" value="${esc(s.rod_hotbar_key||"1")}"><button class="secondary" id="save-rod-key">Save hotbar key</button></div>`);
 } else if(page==="settings"){
  html=pageHeader("Settings","Personalise the desktop client. Changes are persisted in your local Zero Client settings file.")+
  card("Profile",settingRow("Display name","Used in the welcome header.",`<input id="username" class="text-input" maxlength="24" value="${esc(s.username||"Z3R0F")}"><button class="secondary" id="save-username">Save</button>`))+
  card("Window",settingRow("Always on top","Keep Zero Client above other windows.",`<label class="toggle"><input type="checkbox" id="always-on-top" ${s.always_on_top?"checked":""}><span></span></label>`))+
  card("Global hotkeys",Object.entries({start_stop:"Start / Stop",emergency_stop:"Emergency Stop",pause_all:"Pause All",toggle_auto_fishing:"Toggle Auto Fishing",toggle_auto_reel:"Toggle Auto Reel",toggle_perfect_cast:"Toggle Perfect Cast"}).map(([key,label])=>settingRow(label,`Action key: ${key.replaceAll("_"," ")}`,`<input class="text-input hotkey-input" data-hotkey="${key}" maxlength="24" value="${esc(k[key]||"")}">`)).join("")+`<div class="page-actions"><button class="primary" id="save-hotkeys">Save hotkeys</button><button class="secondary" id="reset-settings">Reset preferences</button></div>`);
 } else if(page==="statistics"){
  const daily=workspace.dailyOutcomes||{},days=Object.keys(daily).sort().slice(-7),values=days.map(d=>({day:d,...daily[d]}));
  const max=Math.max(1,...values.map(v=>Number(v.caught||0)+Number(v.lost||0)));
  html=pageHeader("Statistics","Persisted outcome counts from explicit screen-confirmed caught/lost events.")+
  `<div class="workspace-grid four">${card("Caught",`<div class="big-stat">${workspace.lifetimeCatches||0}</div>`)}${card("Lost",`<div class="big-stat">${workspace.lifetimeLosses||0}</div>`)}${card("Success rate",`<div class="big-stat">${(workspace.lifetimeCatches+workspace.lifetimeLosses)?(100*workspace.lifetimeCatches/(workspace.lifetimeCatches+workspace.lifetimeLosses)).toFixed(1)+"%":"0%"}</div>`)}${card("Fishing time",`<div class="big-stat">${fmt(workspace.totalFishingSeconds||0)}</div>`)}`+
  card("Catches per day",`<div class="chart-bars">${values.length?values.map(v=>`<div class="chart-day"><div class="bar-stack"><i class="caught-bar" style="height:${Math.max(2,100*Number(v.caught||0)/max)}%"></i><i class="lost-bar" style="height:${Math.max(2,100*Number(v.lost||0)/max)}%"></i></div><small>${esc(v.day.slice(5))}</small><b>${Number(v.caught||0)} / ${Number(v.lost||0)}</b></div>`).join(""):'<p class="muted-note">No confirmed outcome history yet.</p>'}</div><p class="muted-note">Bar labels show caught / lost. No sample values are generated.</p>`);
 } else if(page==="logs"){
  const logs=workspace.logs||"";
  html=pageHeader("Logs","Search and export the real local application log. Clearing requires confirmation.")+
  card("Activity log",`<div class="log-toolbar"><input id="log-filter" class="text-input" placeholder="Filter log messages…"><button class="secondary" id="refresh-logs">Refresh</button><button class="secondary" id="export-logs">Export</button><button class="danger" id="clear-logs">Clear logs</button></div><pre id="log-output" class="log-output">${esc(logs||"No log entries yet.")}</pre><small id="log-count" class="muted-note">${logs?logs.split("\n").filter(Boolean).length:0} lines</small>`);
 } else if(page==="rods"){
  const profiles=workspace.profiles||[];
  html=pageHeader("Rod Profiles","Create and select saved rod workflow profiles. Visual calibration templates are managed by the calibration wizard.")+
  `<div class="page-actions"><button class="primary" id="add-profile">Add rod profile</button><button class="secondary" id="open-calibration">Open rod calibration</button></div><div class="profile-list">${profiles.map(p=>`<article class="profile-card"><div><strong>${esc(p.name)}</strong><small>${esc(p.minigame_type)} minigame · ${p.shake_required?"Shake required":"No shake"} ${p.name===workspace.activeRod?"· ACTIVE":""}</small><small>${esc(p.variant_name||"No variant")} · lure speed ${p.lure_speed_percent==null?"unknown":esc(p.lure_speed_percent)+"%"}</small></div><div class="profile-actions"><button class="secondary" data-select-profile="${esc(p.name)}">${p.name===workspace.activeRod?"Selected":"Select"}</button><button class="secondary" data-duplicate-profile="${esc(p.name)}">Duplicate</button><button class="secondary" data-edit-profile="${esc(p.name)}">Edit</button><button class="danger" data-delete-profile="${esc(p.name)}">Delete</button></div></article>`).join("")}</div><p class="muted-note">The current RodProfile schema stores shake requirement, minigame family/name, lure speed, variant and mastery. Per-colour tolerance and reel timing are held in calibration data, not fabricated as profile fields.</p>`;
 } else if(page==="support"){
  html=pageHeader("Support","Setup guidance, diagnostics and community support.")+
  card("Getting started",`<ol class="setup-list"><li>Open Roblox Player and launch Fisch.</li><li>Open Zero Client and confirm Roblox is detected.</li><li>Open Rod Profiles → Rod Calibration and capture the required visible regions and templates.</li><li>Run the detector replay using a current captured frame.</li><li>Start fishing only after calibration reports complete; keep F7 available as the emergency stop.</li></ol>`)+
  card("Community",`<p class="muted-note">Join the Zero Client Discord for help and release updates.</p><button class="primary" id="support-discord">Join Discord</button>`)+
  card("Bug report",`<p class="muted-note">Copy the current application log so you can include it in a support report.</p><button class="secondary" id="copy-logs">Copy logs</button>`);
 }
 $("page-view").innerHTML=html;$("page-view").dataset.renderedPage=page;
 wirePage(page);
}
function wirePage(page){
 if(page==="fishing"){
  $("page-start").onclick=()=>callApi("start_fishing");$("page-stop").onclick=()=>callApi("stop_fishing");$("page-calibrate").onclick=()=>callApi("open_calibration");
  ["cast_hold_ms","shake_delay_ms","reel_sensitivity","delay_between_casts_ms","colour_tolerance","reel_response_timeout_ms","post_catch_delay_ms"].forEach(id=>{const el=$(id),out=el.nextElementSibling;el.oninput=()=>out.textContent=el.value+(id==="reel_sensitivity"?"":id==="colour_tolerance"?"°":" ms");el.onchange=async()=>{const r=await callApi("update_setting",id,Number(el.value));if(r?.ok){workspace.settings[id]=Number(el.value);toast("Preference saved.");}};});
 }else if(page==="automations"){
  document.querySelectorAll("[data-automation]").forEach(el=>el.onchange=async()=>{const key=el.dataset.automation,r=await callApi("set_automation",key,el.checked);if(!r?.ok)el.checked=!el.checked;else{workspace.automations[key]=el.checked;updateAutomationBadge();toast("Automation preference saved.");}});
  $("save-rod-key").onclick=async()=>{const r=await callApi("update_setting","rod_hotbar_key",$("rod-hotbar-key").value);if(r?.ok){workspace.settings.rod_hotbar_key=$("rod-hotbar-key").value;toast("Hotbar key saved.");}};
 }else if(page==="settings"){
  $("save-username").onclick=async()=>{const v=$("username").value.trim(),r=await callApi("update_setting","username",v);if(r?.ok){workspace.settings.username=v;$("welcome-username").textContent=v;toast("Display name saved.");}};
  $("always-on-top").onchange=async e=>{const r=await callApi("update_setting","always_on_top",e.target.checked);if(r?.ok)workspace.settings.always_on_top=e.target.checked;else e.target.checked=!e.target.checked;};
  $("save-hotkeys").onclick=async()=>{const vals={};document.querySelectorAll("[data-hotkey]").forEach(el=>vals[el.dataset.hotkey]=el.value);const r=await callApi("update_keybinds",vals);if(r?.ok){workspace.keybinds=r.value;toast("Hotkeys saved and re-registered.");}};
  $("reset-settings").onclick=async()=>{if(!confirm("Reset display and timing preferences to their defaults? Your statistics, logs and rod profiles will be kept."))return;const defaults={username:"Z3R0F",always_on_top:false,rod_hotbar_key:"1",cast_hold_ms:4000,shake_delay_ms:150,reel_sensitivity:70,delay_between_casts_ms:1000,colour_tolerance:0,reel_response_timeout_ms:350,post_catch_delay_ms:1000};for(const [key,value] of Object.entries(defaults)){const r=await callApi("update_setting",key,value);if(!r?.ok)return;}await refresh();toast("Preferences reset.");};
 }else if(page==="logs"){
  const output=$("log-output"),filter=$("log-filter");filter.oninput=()=>{const all=workspace.logs||"",term=filter.value.toLowerCase();const lines=all.split("\n").filter(line=>line.toLowerCase().includes(term));output.textContent=lines.join("\n")||"No matching log entries."; $("log-count").textContent=lines.length+" lines";};
  $("refresh-logs").onclick=async()=>{const r=await callApi("get_logs");if(r?.ok){workspace.logs=r.value;output.textContent=r.value||"No log entries yet.";filter.dispatchEvent(new Event("input"));}};
  $("export-logs").onclick=async()=>{const r=await callApi("export_logs");if(!r?.ok)return;const blob=new Blob([r.value||""],{type:"text/plain;charset=utf-8"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download="zero-client.log";document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);toast("Log download prepared.");};
  $("clear-logs").onclick=async()=>{if(!confirm("Permanently clear the current application log?"))return;const r=await callApi("clear_logs");if(r?.ok){workspace.logs="";output.textContent="Log cleared.";toast("Logs cleared.");}};
 }else if(page==="rods"){
  $("add-profile").onclick=()=>editProfile(null);
  $("open-calibration").onclick=()=>callApi("open_calibration");
  document.querySelectorAll("[data-select-profile]").forEach(b=>b.onclick=async()=>{const r=await callApi("select_rod_profile",b.dataset.selectProfile);if(r?.ok){await refresh();toast("Active rod profile changed.");}});
  document.querySelectorAll("[data-duplicate-profile]").forEach(b=>b.onclick=async()=>{const r=await callApi("duplicate_rod_profile",b.dataset.duplicateProfile);if(r?.ok){await refresh();toast("Profile duplicated as "+r.value);}});
  document.querySelectorAll("[data-edit-profile]").forEach(b=>b.onclick=()=>editProfile(workspace.profiles.find(p=>p.name===b.dataset.editProfile)));
  document.querySelectorAll("[data-delete-profile]").forEach(b=>b.onclick=async()=>{if(!confirm("Delete rod profile '"+b.dataset.deleteProfile+"'?"))return;const r=await callApi("delete_rod_profile",b.dataset.deleteProfile);if(r?.ok){await refresh();toast("Profile deleted.");}});
 }else if(page==="support"){
  $("support-discord").onclick=()=>callApi("open_discord");
  $("copy-logs").onclick=async()=>{try{await navigator.clipboard.writeText(workspace.logs||"");toast("Logs copied.");}catch{toast("Clipboard access was blocked by the desktop runtime.");}};
 }
}
function editProfile(profile){
 const p=profile||{name:"",shake_required:true,minigame_type:"standard",minigame_name:"",lure_speed_percent:"",variant_name:"",mastery_unlocked:false};
 const name=prompt("Rod profile name:",p.name);if(name===null)return;
 const family=prompt("Minigame family (standard or custom):",p.minigame_type);if(family===null)return;
 const minigame=family==="custom"?prompt("Custom minigame name:",p.minigame_name||""): "";
 const speed=prompt("Effective lure speed percent (leave blank if unknown):",p.lure_speed_percent??"");if(speed===null)return;
 const variant=prompt("Variant name (optional):",p.variant_name||"");if(variant===null)return;
 const shake=confirm("Does this rod require shake prompts? Choose OK for yes, Cancel for no.");
 callApi("save_rod_profile",{name,shake_required:shake,minigame_type:family,minigame_name:minigame||"",lure_speed_percent:speed===""?null:Number(speed),variant_name:variant,mastery_unlocked:!!p.mastery_unlocked}).then(async r=>{if(r?.ok){await refresh();toast("Rod profile saved.");}});
}

/* Browser-owned calibration workspace: all drawing and selection stay in pywebview's web UI. */
let calibrationImage=null, calibrationSelection=null, calibrationDrag=null;
const calibrationStages=["cast","shake","bite","reel","progress","catch","failure","rod_identity"];
function calibrationRect(){
 const canvas=$("calibration-canvas"),r=calibrationSelection;
 if(!r||!canvas.width||!canvas.height)return null;
 const x=Math.min(r.x0,r.x1),y=Math.min(r.y0,r.y1),right=Math.max(r.x0,r.x1),bottom=Math.max(r.y0,r.y1);
 if(right-x<2||bottom-y<2)return null;
 return {x:x/canvas.width,y:y/canvas.height,width:(right-x)/canvas.width,height:(bottom-y)/canvas.height};
}
async function openCalibration(){
 const result=await callApi("open_calibration");if(!result?.ok)return;
 const s=result.value;if(!s.preview){toast("Start screen monitoring before calibrating.");return;}
 $("calibration-modal").hidden=false;
 $("calibration-summary").textContent=s.rod+" · "+s.frameWidth+" × "+s.frameHeight+" · "+(s.ready?"Calibration complete":"Setup incomplete");
 $("calibration-status").textContent="Missing regions: "+s.missingRegions.join(", ")+" · colours: "+s.missingColours.join(", ")+" · templates: "+s.missingTemplates.join(", ");
 const canvas=$("calibration-canvas"),ctx=canvas.getContext("2d"),img=new Image();
 img.onload=()=>{canvas.width=img.naturalWidth;canvas.height=img.naturalHeight;calibrationImage=img;calibrationSelection=null;ctx.drawImage(img,0,0);drawCalibrationSelection();};
 img.src=s.preview;
}
function drawCalibrationSelection(){const canvas=$("calibration-canvas"),ctx=canvas.getContext("2d");if(!calibrationImage)return;ctx.clearRect(0,0,canvas.width,canvas.height);ctx.drawImage(calibrationImage,0,0);if(calibrationSelection){const r=calibrationSelection;ctx.strokeStyle="#c084fc";ctx.lineWidth=Math.max(2,canvas.width/700);ctx.fillStyle="rgba(168,85,247,.14)";ctx.fillRect(r.x0,r.y0,r.x1-r.x0,r.y1-r.y0);ctx.strokeRect(r.x0,r.y0,r.x1-r.x0,r.y1-r.y0);}}
function calibrationPoint(e){const c=$("calibration-canvas"),r=c.getBoundingClientRect();return {x:Math.max(0,Math.min(c.width,(e.clientX-r.left)*c.width/r.width)),y:Math.max(0,Math.min(c.height,(e.clientY-r.top)*c.height/r.height))};}
$("calibration-canvas").addEventListener("pointerdown",e=>{if(!calibrationImage)return;const p=calibrationPoint(e);calibrationDrag=p;calibrationSelection={x0:p.x,y0:p.y,x1:p.x,y1:p.y};$("calibration-canvas").setPointerCapture(e.pointerId);drawCalibrationSelection();});
$("calibration-canvas").addEventListener("pointermove",e=>{if(!calibrationDrag)return;const p=calibrationPoint(e);calibrationSelection.x1=p.x;calibrationSelection.y1=p.y;drawCalibrationSelection();});
$("calibration-canvas").addEventListener("pointerup",()=>{calibrationDrag=null;});
$("calibration-close").onclick=()=>{$("calibration-modal").hidden=true;};
async function saveCalibration(action){
 const rect=calibrationRect();if(!rect){toast("Drag a selection on the captured frame first.");return;}
 const stage=$("calibration-stage").value;
 const method=action==="region"?"save_calibration_region":action==="template"?"save_calibration_template":"save_calibration_colour";
 const args=action==="colour"?[$("calibration-colour").value,rect]:[stage,rect];
 const result=await callApi(method,...args);if(result?.ok){const s=result.value;$("calibration-summary").textContent=s.rod+" · "+s.frameWidth+" × "+s.frameHeight+" · "+(s.ready?"Calibration complete":"Setup incomplete");$("calibration-status").textContent="Saved "+action+". Missing regions: "+s.missingRegions.join(", ")+" · colours: "+s.missingColours.join(", ")+" · templates: "+s.missingTemplates.join(", ");toast("Calibration "+action+" saved.");await refresh();}
}
$("calibration-save-region").onclick=()=>saveCalibration("region");
$("calibration-save-template").onclick=()=>saveCalibration("template");
$("calibration-save-colour").onclick=()=>saveCalibration("colour");
$("calibration-clear-region").onclick=async()=>{const r=await callApi("clear_calibration_region",$("calibration-stage").value);if(r?.ok){toast("Calibration region cleared.");$("calibration-status").textContent="Region cleared.";await refresh();}};
