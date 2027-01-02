"use strict";
const DESIGN_W = 1672, DESIGN_H = 941;
const $ = id => document.getElementById(id);
const root = $("scale-root");
let scale = 1;
function fit() {
  scale = Math.min(innerWidth / DESIGN_W, innerHeight / DESIGN_H);
  root.style.transform = `scale(${scale})`;
  root.style.left = `${(innerWidth - DESIGN_W * scale) / 2}px`;
  root.style.top = `${(innerHeight - DESIGN_H * scale) / 2}px`;
}
addEventListener("resize", fit);
fit();

let state = null, workspace = null, page = "dashboard", toastTimer = 0, shownError = 0, shownReminder = null;

const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const icon = (name, cls = "icon") => `<svg class="${cls}"><use href="assets/icons.svg#${name}"></use></svg>`;

function toast(message) {
  const el = $("toast");
  el.textContent = message;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 4200);
}

/* Every bridge call answers {ok, value} or {ok: false, error}. */
async function api(name, ...args) {
  const method = window.pywebview?.api?.[name];
  if (!method) return { ok: false, error: "Zero Client is still starting." };
  try {
    return await method(...args);
  } catch (error) {
    return { ok: false, error: error?.message || "That did not work." };
  }
}
async function act(name, ...args) {
  const result = await api(name, ...args);
  if (!result.ok) toast(result.error);
  return result;
}

/* ---- in-app dialog (instead of browser prompt/confirm boxes) ---- */
let dialogResolve = null;
function dialog({ title, body, ok = "OK", cancel = "Cancel" }) {
  if (dialogResolve) dialogResolve(null);
  $("dialog-title").textContent = title;
  $("dialog-body").innerHTML = body;
  $("dialog-ok").textContent = ok;
  $("dialog-cancel").textContent = cancel || "";
  $("dialog-cancel").hidden = !cancel;
  $("dialog").hidden = false;
  return new Promise(resolve => { dialogResolve = resolve; });
}
function closeDialog(value) {
  $("dialog").hidden = true;
  const resolve = dialogResolve;
  dialogResolve = null;
  if (resolve) resolve(value);
}
$("dialog-form").addEventListener("submit", e => {
  e.preventDefault();
  closeDialog(Object.fromEntries([...$("dialog-body").querySelectorAll("[name]")]
    .map(el => [el.name, el.type === "checkbox" ? el.checked : el.value])));
});
$("dialog-cancel").addEventListener("click", () => closeDialog(null));
const confirmBox = async (title, message, ok) =>
  (await dialog({ title, body: `<p class="message">${esc(message)}</p>`, ok })) !== null;

/* ---- dashboard ---- */
function fmt(seconds) {
  const s = Math.max(0, Math.floor(Number(seconds) || 0));
  return [Math.floor(s / 3600), Math.floor(s % 3600 / 60), s % 60].map(v => String(v).padStart(2, "0")).join(":");
}
function ago(iso) {
  const t = Date.parse(iso);
  if (!Number.isFinite(t)) return "";
  const m = Math.max(0, Math.floor((Date.now() - t) / 60000));
  return m < 1 ? "Just now" : m < 60 ? `${m}m ago` : m < 1440 ? `${Math.floor(m / 60)}h ago` : `${Math.floor(m / 1440)}d ago`;
}
const activityColour = { good: "green", warn: "amber", error: "red", info: "blue" };

function renderDetectors(s) {
  const marks = { seen: "circle-check", ready: "circle-check", setup: "lock", off: "alert-triangle" };
  const hints = { seen: "Seen on screen just now", ready: "Set up; not on screen right now", setup: "Needs calibration. Click to set it up.", off: "Zero Client is not watching the screen" };
  const list = $("detector-list");
  const signature = s.detectors.map(d => d.key + d.state).join();
  if (list.dataset.signature !== signature) {
    list.dataset.signature = signature;
    list.innerHTML = s.detectors.map(d => `<button class="${d.state}" data-key="${d.key}" title="${hints[d.state]}">${icon(marks[d.state], "mark")}<span>${esc(d.label)}</span></button>`).join("");
  }
  const setup = s.detectors.some(d => d.state === "setup");
  const watching = s.detectors.some(d => d.key === "capture" && d.state === "seen");
  const pill = $("detector-summary");
  pill.textContent = setup ? "Needs Setup" : watching ? "All Good" : "Standby";
  pill.classList.toggle("warn", setup || !watching);
  const live = $("detector-live");
  live.classList.toggle("on", watching);
  live.innerHTML = watching ? `${icon("circle-check")}Detectors Active!` : "Not watching yet";
}

function applyState(s) {
  state = s;
  $("fish-count").textContent = s.catches;
  $("session-time").textContent = fmt(s.sessionSeconds);
  $("success-rate").textContent = `${Math.round(Number(s.successRate) || 0)}%`;
  $("rank-level").textContent = `Level ${Math.floor(s.lifetimeCatches / 100) + 1}`;

  const busy = s.fishing || s.starting;
  $("start-fishing").disabled = busy || s.pauseAll;
  $("stop-fishing").disabled = !busy;
  const [colour, label] = s.fishing ? ["green", "Fishing"] : s.starting ? ["amber", "Starting…"]
    : s.pauseAll ? ["amber", "Paused"] : s.problems.length ? ["amber", "Needs Setup"]
    : !s.robloxFound ? ["red", "Waiting for Roblox"] : ["green", "Ready to Fish"];
  $("fishing-state").innerHTML = `<i class="dot ${colour}"></i><span>${label}</span>`;

  const hint = $("start-hint");
  const problem = !busy && (s.pauseAll ? "Pause All is on. Turn it off in Automations." : s.problems[0]);
  hint.textContent = busy ? s.status : problem || `Press ${s.keys.startStop} to start and ${s.keys.stop} to stop.`;
  $("start-fishing").title = s.keys.startStop;
  $("stop-fishing").title = s.keys.stop;
  hint.title = busy ? s.status : s.problems.join("\n");
  hint.classList.toggle("warn", !!problem);

  $("connection").innerHTML = `<i class="dot ${s.robloxFound ? "green" : "red"}"></i><span>${s.robloxFound ? "Connected" : "Not Found"}</span>`;
  $("auto-reel").checked = s.autoReel;
  $("auto-cast").checked = s.autoCast;
  $("auto-shake").checked = s.autoShake;
  $("automation-count").textContent = [s.autoReel, s.autoCast, s.autoShake, s.autoEquipRod].filter(Boolean).length;

  renderDetectors(s);
  const image = $("preview-image");
  image.hidden = !s.preview;
  $("preview-placeholder").hidden = !!s.preview;
  if (s.preview) image.src = s.preview;

  $("activity-list").innerHTML = s.activity.length
    ? s.activity.map(a => `<div class="activity-row"><i class="dot ${activityColour[a.kind] || "purple"}"></i><span title="${esc(a.text)}">${esc(a.text)}</span><small>${ago(a.timestamp)}</small></div>`).join("")
    : '<div class="activity-empty">No activity yet.</div>';

  $("footer-status").textContent = s.fishing ? s.status : s.error ? s.status : "Zero Client is ready!";
  $("performance-status").textContent = s.error ? "Needs attention" : s.fishing ? "Fishing" : "Running smoothly";

  if (s.error && s.error.id !== shownError && $("dialog").hidden) showError(s.error);
  if (s.reminder && s.reminder !== shownReminder && $("dialog").hidden) {
    shownReminder = s.reminder;
    dialog({ title: "Aquarium reminder", body: `<p class="message">${esc(s.reminder)}</p>`, cancel: "" })
      .then(() => api("dismiss_reminder").then(() => { shownReminder = null; }));
  }
}

async function showError(error) {
  shownError = error.id;
  const calibrate = /calibrat/i.test(error.message);
  const answer = await dialog({
    title: error.title,
    body: `<p class="message">${esc(error.message)}</p>`,
    ok: calibrate ? "Calibrate now" : "OK",
    cancel: calibrate ? "Close" : "",
  });
  await api("dismiss_error", error.id);
  if (answer && calibrate) openCalibration();
}

let refreshing = null;
async function fetchState() {
  const result = await api("get_state");
  if (result.ok) applyState(result.value);
}
/* A call made during a poll waits and reads again, so it never redraws with old values. */
async function refresh() {
  while (refreshing) await refreshing;
  refreshing = fetchState().finally(() => { refreshing = null; });
  await refreshing;
}

async function loadWorkspace() {
  const result = await api("get_workspace_data");
  if (!result.ok) return;
  workspace = result.value;
  $("welcome-username").textContent = workspace.settings.username || "Z3R0F";
  const select = $("rod-select");
  select.innerHTML = workspace.profiles.map(p => `<option value="${esc(p.name)}">${esc(p.name)}</option>`).join("");
  select.value = workspace.activeRod;
}
async function reload() {
  await loadWorkspace();
  await refresh();
  if (page !== "dashboard") renderPage();
}

async function setPage(next) {
  page = next;
  document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.page === next));
  $("dashboard-page").hidden = next !== "dashboard";
  $("page-view").hidden = next === "dashboard";
  $("page-view").scrollTop = 0;
  await reload();
}

async function startFishing() {
  await api("start_fishing"); // failures arrive as an in-app error with details
  refresh();
}
async function stopFishing() {
  await act("stop_fishing");
  refresh();
}
async function testDetectors() {
  const result = await act("test_detectors");
  if (!result.ok) return;
  const rows = Object.entries(result.value).filter(([, v]) => v !== null)
    .map(([k, v]) => `<div class="setting-row"><strong>${esc(k)}</strong><span>${v ? "✓ on screen" : "not on screen"}</span></div>`).join("");
  dialog({ title: "Detector test", body: `${rows}<p class="note">This checks one picture. Something is only "on screen" if Fisch is showing it right now. Nothing was clicked.</p>`, cancel: "" });
}

document.querySelectorAll("[data-page]").forEach(b => b.addEventListener("click", () => setPage(b.dataset.page)));
$("start-fishing").addEventListener("click", startFishing);
$("stop-fishing").addEventListener("click", stopFishing);
$("start-hint").addEventListener("click", () => {
  if (!$("start-hint").classList.contains("warn")) return;
  if (state.pauseAll) setPage("automations");
  else if (/custom minigame|rod profile/i.test(state.problems[0] || "")) setPage("rods");
  else openCalibration();
});
$("connection").addEventListener("click", async () => {
  const result = await act("rescan_roblox");
  if (result.ok) toast(result.value ? "Roblox window found." : "Roblox was not found. Open Fisch and keep the window visible.");
  refresh();
});
$("fisch-button").addEventListener("click", () => act("focus_roblox"));
$("catch-label").addEventListener("click", () => toast("Catch checking is always on, so results are never guessed."));
for (const [id, key] of [["auto-reel", "auto_reel"], ["auto-cast", "perfect_cast"], ["auto-shake", "auto_shake"]]) {
  $(id).addEventListener("change", async () => { await act("set_automation", key, $(id).checked); refresh(); });
}
$("rod-select").addEventListener("change", async () => { await act("select_rod_profile", $("rod-select").value); reload(); });
$("detector-list").addEventListener("click", e => {
  const row = e.target.closest("button");
  if (!row) return;
  if (row.classList.contains("setup")) openCalibration(row.dataset.key);
  else testDetectors();
});
document.querySelectorAll("[data-action]").forEach(b => b.addEventListener("click", () => {
  const action = b.dataset.action;
  if (action === "calibrate") openCalibration();
  else if (action === "test") testDetectors();
  else setPage(action);
}));
$("discord-button").addEventListener("click", () => act("open_discord"));
async function checkUpdates(quiet) {
  const version = () => state ? `v${state.version}` : "";
  if (!quiet) $("version-status").textContent = "Checking…";
  const result = await (quiet ? api : act)("check_updates", quiet);
  if (!result.ok) { if (!quiet) $("version-status").textContent = `${version()} • Check failed`; return; }
  if (!result.value) return; // checking at start is switched off
  const { latest, tag, canInstall, appOnly, url } = result.value;
  if (!tag) { $("version-status").textContent = `${version()} • No updates published`; return; }
  $("version-status").textContent = latest ? `${version()} • Latest Version` : `${version()} • Update to ${tag}`;
  if (latest || quiet) return;
  const body = canInstall
    ? `<p class="message">Zero Client will ${appOnly ? "download the new app files and restart" : `close, install ${esc(tag)} and open again`}. Your settings and calibration are kept.</p>`
    : `<p class="message">${esc(tag)} is out, but this copy cannot update itself. Download it from:\n${esc(url)}</p>`;
  if (!await dialog({ title: `Update to ${tag}?`, body, ok: canInstall ? "Update" : "OK", cancel: canInstall ? "Not now" : "" }) || !canInstall) return;
  $("version-status").textContent = "Downloading update…";
  const installed = await act("install_update");
  $("version-status").textContent = installed.ok ? `${version()} • Installing ${tag}…` : `${version()} • Update failed`;
}
$("updates-button").addEventListener("click", () => checkUpdates(false));
$("minimise").addEventListener("click", () => act("minimize"));
$("maximise").addEventListener("click", () => act("toggle_maximize"));
$("close").addEventListener("click", () => api("close").then(refresh));
$("titlebar").addEventListener("dblclick", () => act("toggle_maximize"));
document.addEventListener("keydown", e => {
  // Global hotkeys already handle these when Windows registered them.
  if (!state || state.hotkeysActive) return;
  const key = e.key.toUpperCase(), stop = key === state.keys.stop.toUpperCase();
  if (!stop && key !== state.keys.startStop.toUpperCase()) return;
  e.preventDefault();
  if (stop) stopFishing();
  else if (state?.fishing || state?.starting) stopFishing();
  else startFishing();
});

/* ---- pages ---- */
const heading = (title, sub) => `<div class="page-heading"><h2>${title}</h2><p>${sub}</p></div>`;
const card = (title, body) => `<article class="card">${title ? `<h3>${title}</h3>` : ""}${body}</article>`;
const row = (label, note, control) => `<div class="setting-row"><div><strong>${label}</strong><small>${note}</small></div>${control}</div>`;
const toggle = (attrs, on) => `<label><input type="checkbox" ${attrs} ${on ? "checked" : ""}><span class="switch"></span></label>`;

const SLIDERS = [
  ["cast_hold_ms", "Longest cast hold", 250, 10000, 50, " ms", "The mouse is always released by this time."],
  ["shake_delay_ms", "Shake confirmation", 50, 1500, 50, " ms", "How long a shake button must be visible before it is clicked."],
  ["reel_sensitivity", "Reel strictness", 1, 100, 1, "", "Higher means the reel must be seen more clearly before the mouse moves."],
  ["colour_tolerance", "Colour tolerance", 0, 90, 1, "°", "Raise only if calibrated colours are being missed."],
  ["reel_response_timeout_ms", "Reel response timeout", 100, 1500, 25, " ms", "If the bar stops responding for this long, everything is released."],
  ["post_catch_delay_ms", "Pause after a catch", 0, 10000, 100, " ms", "Wait before the next cast."],
  ["delay_between_casts_ms", "Pause after a lost fish", 100, 5000, 50, " ms", "Wait before trying again."],
];
const DEFAULTS = { username: "Z3R0F", always_on_top: false, rod_hotbar_key: "1", cast_hold_ms: 4000, shake_delay_ms: 150, reel_sensitivity: 70, delay_between_casts_ms: 1000, colour_tolerance: 0, reel_response_timeout_ms: 350, post_catch_delay_ms: 1000 };
const HOTKEYS = { start_stop: "Start / Stop", emergency_stop: "Emergency stop", pause_all: "Pause All", toggle_auto_fishing: "Toggle Auto Fishing", toggle_auto_reel: "Toggle Auto Reel", toggle_perfect_cast: "Toggle Perfect Cast" };

const PAGES = {
  fishing() {
    const s = workspace.settings;
    return heading("Auto Fishing", "Cast, shake, reel and check the result, over and over.") +
      card("Controls", `<div class="actions"><button class="primary" id="page-start">Start Fishing</button><button class="secondary" id="page-stop">Stop Fishing</button><button class="secondary" id="page-calibrate">Calibrate Screen</button></div><p class="note">${esc(state?.status || "")}</p>`) +
      `<div class="grid two">${SLIDERS.map(([key, label, min, max, step, unit, note]) => card(label,
        `<div class="range-row"><input type="range" id="${key}" min="${min}" max="${max}" step="${step}" value="${Number(s[key])}" data-unit="${unit}"><output>${Number(s[key])}${unit}</output></div><p class="note">${note}</p>`)).join("")}</div>
      <p class="note">Timing changes apply the next time you press Start.</p>`;
  },
  automations() {
    const a = workspace.automations, s = workspace.settings;
    const on = [["auto_reel", "Auto Reel", "Holds and releases the mouse to keep the bar on the fish."],
      ["perfect_cast", "Perfect Cast", "Releases the cast at the top of the meter."],
      ["auto_shake", "Auto Shake", "Clicks the shake button when it appears."],
      ["auto_equip_rod", "Auto Equip Rod", "Presses your rod's hotbar key once when fishing starts."],
      ["aquarium_reminder", "Aquarium reminder", "Reminds you every hour to check your aquarium. It does not spend anything."]];
    const locked = ["Auto Aquarium", "Auto Totems", "Auto Potions", "Appraiser", "Treasure Appraiser", "Custom rod minigames"];
    return heading("Automations", "Nothing here works unless Roblox is the active window.") +
      card("Fishing", on.map(([k, label, note]) => row(label, note, toggle(`data-automation="${k}"`, a[k]))).join("")) +
      `<div class="grid two">${card("Rod hotbar key", `<div class="inline"><input id="rod-hotbar-key" class="text-input" maxlength="8" value="${esc(s.rod_hotbar_key)}"><button class="secondary" id="save-rod-key">Save</button></div>`)}
      ${card("Pause All", row("Pause every automation", "Stops fishing immediately and blocks Start.", toggle('id="pause-all"', state?.pauseAll)))}</div>` +
      card("Not available yet", `<p class="note">These stay locked until they can be built from real screenshots of each screen. Zero Client will never spend in-game money on a guess.</p>` +
        locked.map(name => `<div class="setting-row locked"><strong>${name}</strong>${icon("lock")}</div>`).join(""));
  },
  settings() {
    const s = workspace.settings, k = workspace.keybinds;
    return heading("Settings", "Saved on this computer.") +
      card("Profile", row("Display name", "Shown in the welcome message.", `<div class="inline"><input id="username" class="text-input" maxlength="24" value="${esc(s.username)}"><button class="secondary" id="save-username">Save</button></div>`)) +
      card("Window", row("Always on top", "Keep Zero Client above other windows.", toggle('id="always-on-top"', s.always_on_top))) +
      card("Hotkeys", Object.entries(HOTKEYS).map(([key, label]) => row(label, "Works while Roblox is focused.", `<input class="text-input hotkey-input" data-hotkey="${key}" maxlength="24" value="${esc(k[key])}">`)).join("") +
        `<div class="actions"><button class="primary" id="save-hotkeys">Save hotkeys</button><button class="secondary" id="reset-settings">Reset preferences</button></div>`);
  },
  statistics() {
    const w = workspace, total = w.lifetimeCatches + w.lifetimeLosses;
    const days = Object.keys(w.dailyOutcomes).sort().slice(-10);
    const max = Math.max(1, ...days.flatMap(d => [w.dailyOutcomes[d].caught || 0, w.dailyOutcomes[d].lost || 0]));
    const bar = (n, cls) => `<i class="${cls}" style="height:${n ? Math.max(3, 170 * n / max) : 0}px"></i>`;
    return heading("Statistics", "Counted only when the result was seen on screen.") +
      `<div class="grid four">${[["Caught", w.lifetimeCatches], ["Lost", w.lifetimeLosses], ["Success rate", total ? `${(100 * w.lifetimeCatches / total).toFixed(1)}%` : "0%"], ["Fishing time", fmt(w.totalFishingSeconds)]].map(([t, v]) => card(t, `<div class="big-stat">${v}</div>`)).join("")}</div>` +
      card("Last days (purple caught, pink lost)", days.length ? `<div class="chart">${days.map(d => { const v = w.dailyOutcomes[d]; return `<div class="chart-day"><div class="bars">${bar(v.caught || 0, "caught")}${bar(v.lost || 0, "lost")}</div><small>${esc(d.slice(5))}</small><small>${v.caught || 0} / ${v.lost || 0}</small></div>`; }).join("")}</div>` : '<p class="note">No results recorded yet.</p>');
  },
  logs() {
    return heading("Logs", "What Zero Client has been doing.") +
      card("", `<div class="actions"><button class="primary" id="copy-report">Copy report</button><input id="log-filter" class="text-input" placeholder="Filter…"><button class="secondary" id="refresh-logs">Refresh</button><button class="secondary" id="copy-logs">Copy</button><button class="secondary" id="export-logs">Save to file</button><button class="danger" id="clear-logs">Clear</button></div><pre id="log-output" class="log-output">Loading…</pre>`);
  },
  rods() {
    return heading("Rod Profiles", "Each rod keeps its own calibration.") +
      `<div class="actions"><button class="primary" id="add-profile">Add rod</button><button class="secondary" id="page-calibrate">Calibrate the selected rod</button></div>` +
      card("Enchant checker", `<div id="enchant-checker"><p class="note">Loading…</p></div>`) +
      workspace.profiles.map((p, i) => card("", `<div class="profile"><div><strong>${esc(p.name)}</strong><p class="note">${p.minigame_type === "standard" ? "Standard minigame" : "Custom minigame (not supported yet)"} · ${p.shake_required ? "Shake" : "No shake"}${p.name === workspace.activeRod ? " · Selected" : ""}</p></div><div class="inline"><button class="${p.name === workspace.activeRod ? "primary" : "secondary"}" data-select="${i}">${p.name === workspace.activeRod ? "Selected" : "Select"}</button><button class="secondary" data-edit="${i}">Edit</button><button class="secondary" data-copy="${i}">Duplicate</button><button class="danger" data-delete="${i}">Delete</button></div></div>`)).join("");
  },
  support() {
    return heading("Support", "Getting set up, and where to ask for help.") +
      card("First time", `<ol class="steps"><li>Open Fisch in the Roblox desktop app and hold your rod.</li><li>Check the top right says Connected.</li><li>Press Calibrate Screen and follow each step.</li><li>Press Start Fishing. ${esc(workspace.keybinds.emergency_stop)} stops everything at any time.</li><li>If you resize the Roblox window, calibrate again.</li></ol>`) +
      card("Before you fish", `<ul class="steps"><li>In Roblox settings, turn off Higher Brightness, Higher Saturation and Wind Shake. They change the colours you calibrated.</li><li>If passive progress markers cover the bars, tone them down or turn them off in Fisch's settings.</li><li>Turn off HDR, Night light and colour filters in Windows.</li><li>Cast from a dock or pier into open water, not from beach sand or while swimming.</li><li>Close the chat and player list so they do not cover shake buttons.</li><li>Keep the camera still and the Roblox window the same size after calibrating.</li></ul>`) +
      card("Something not working?", `<p class="note">Try to fish once, then copy a report and paste it where you are asking for help. It is text only: your settings, calibration boxes and colours, what the detectors see and what happened. No pictures, and your display name is left out.</p><div class="actions"><button class="primary" id="copy-report">Copy report</button></div>`) +
      card("Community", `<p class="note">Ask for help and get release news on Discord.</p><div class="actions"><button class="primary" id="support-discord">Join Discord</button></div>`);
  },
};

function renderPage() {
  if (!workspace || page === "dashboard") return;
  $("page-view").innerHTML = PAGES[page]();
  WIRE[page]?.();
}

const on = (id, fn) => { const el = $(id); if (el) el.onclick = fn; };
const WIRE = {
  fishing() {
    on("page-start", startFishing);
    on("page-stop", stopFishing);
    on("page-calibrate", () => openCalibration());
    for (const [key] of SLIDERS) {
      const el = $(key);
      el.oninput = () => { el.nextElementSibling.textContent = el.value + el.dataset.unit; };
      el.onchange = async () => { if ((await act("update_setting", key, Number(el.value))).ok) toast("Saved."); loadWorkspace(); };
    }
  },
  automations() {
    document.querySelectorAll("[data-automation]").forEach(el => el.onchange = async () => { await act("set_automation", el.dataset.automation, el.checked); reload(); });
    $("pause-all").onchange = async e => { await act("set_pause_all", e.target.checked); reload(); };
    on("save-rod-key", async () => { if ((await act("update_setting", "rod_hotbar_key", $("rod-hotbar-key").value)).ok) toast("Hotbar key saved."); reload(); });
  },
  settings() {
    on("save-username", async () => { if ((await act("update_setting", "username", $("username").value.trim())).ok) toast("Name saved."); reload(); });
    $("always-on-top").onchange = async e => { await act("update_setting", "always_on_top", e.target.checked); reload(); };
    on("save-hotkeys", async () => {
      const values = Object.fromEntries([...document.querySelectorAll("[data-hotkey]")].map(el => [el.dataset.hotkey, el.value]));
      const result = await act("update_keybinds", values);
      if (result.ok) toast(["Hotkeys saved.", ...result.value.warnings].join("\n"));
      reload();
    });
    on("reset-settings", async () => {
      if (!await confirmBox("Reset preferences?", "Display name, timings, Always on top and the rod hotbar key go back to their defaults. Statistics, logs and rods are kept.", "Reset")) return;
      for (const [key, value] of Object.entries(DEFAULTS)) if (!(await act("update_setting", key, value)).ok) return;
      toast("Preferences reset.");
      reload();
    });
  },
  logs() {
    let text = "";
    const show = () => {
      const term = $("log-filter").value.toLowerCase();
      const lines = text.split("\n").filter(line => line && line.toLowerCase().includes(term));
      $("log-output").textContent = lines.join("\n") || "No log entries.";
      $("log-output").scrollTop = $("log-output").scrollHeight;
    };
    const load = async () => { const r = await act("get_logs"); if (r.ok && page === "logs") { text = r.value; show(); } };
    $("log-filter").oninput = show;
    on("refresh-logs", load);
    on("copy-report", copyReport);
    on("copy-logs", async () => {
      try { await navigator.clipboard.writeText(text); toast("Log copied."); }
      catch { toast("Copy was blocked. Use Save to file instead."); }
    });
    on("export-logs", async () => { const r = await act("export_logs"); if (r.ok && r.value) toast(`Saved to ${r.value}`); });
    on("clear-logs", async () => {
      if (!await confirmBox("Clear the log?", "This permanently removes the log history.", "Clear")) return;
      await act("clear_logs");
      load();
    });
    load();
  },
  rods() {
    loadEnchants();
    on("add-profile", () => editProfile(null));
    on("page-calibrate", () => openCalibration());
    const bind = (key, fn) => document.querySelectorAll(`[data-${key}]`).forEach(b => b.onclick = () => fn(workspace.profiles[Number(b.dataset[key])]));
    bind("select", async p => { await act("select_rod_profile", p.name); reload(); });
    bind("edit", editProfile);
    bind("copy", async p => { await act("duplicate_rod_profile", p.name); reload(); });
    bind("delete", async p => {
      if (!await confirmBox("Delete rod?", `Delete "${p.name}"?`, "Delete")) return;
      await act("delete_rod_profile", p.name);
      reload();
    });
  },
  support() {
    on("support-discord", () => act("open_discord"));
    on("copy-report", copyReport);
  },
};

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; }
  catch {
    const box = document.createElement("textarea");
    box.value = text;
    document.body.append(box);
    box.select();
    const copied = document.execCommand("copy");
    box.remove();
    return copied;
  }
}

async function copyReport() {
  const result = await act("get_report");
  if (!result.ok) return;
  const copied = await copyText(result.value);
  // Always shown, so it can be checked, or selected by hand if copying was blocked.
  dialog({
    title: copied ? "Report copied" : "Select the text and press Ctrl+C",
    body: `<textarea class="report-text" readonly>${esc(result.value)}</textarea>`,
    ok: "Done", cancel: "",
  });
}

const barWidth = v => v === null ? "not measured yet" : `${Math.round(v * 100)}% of the track`;

function showEnchants(data) {
  const host = $("enchant-checker");
  if (!host) return;
  const select = (id, label, value) => `<label class="inline">${label} <select class="text-input" id="${id}"><option value="">None</option>${data.names.map(n => `<option ${n === value ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label>`;
  host.innerHTML = `<p class="note">Pick the enchants on ${esc(data.rod)} to see what they change.</p>` +
    `<div class="actions">${select("enchant-first", "Enchant", data.enchants[0])}${select("enchant-second", "Second enchant", data.enchants[1])}</div>` +
    (data.effects.length ? `<ul class="steps">${data.effects.map(line => `<li>${esc(line)}</li>`).join("")}</ul>` : "") +
    `<p class="note">Measured bar width: ${barWidth(data.now)}${data.before === null ? "" : `, was ${barWidth(data.before)} before the last enchant change`}. Some fish change it too.</p>` +
    `<p class="note">Reel steering for this rod: ${data.steering}, learned from ${data.reelsLearned} reel${data.reelsLearned === 1 ? "" : "s"}. It adjusts as you fish and starts again when you change enchants.</p>`;
  const save = async () => {
    const result = await act("set_enchants", $("enchant-first").value, $("enchant-second").value);
    if (result.ok) showEnchants(result.value);
  };
  $("enchant-first").onchange = save;
  $("enchant-second").onchange = save;
}

async function loadEnchants() {
  const result = await act("get_enchants");
  if (result.ok) showEnchants(result.value);
}

async function editProfile(profile) {
  const p = profile || { name: "", shake_required: true, minigame_type: "standard", minigame_name: "", lure_speed_percent: null, variant_name: "", mastery_unlocked: false };
  const answer = await dialog({
    title: profile ? "Edit rod" : "Add rod",
    ok: "Save",
    body: `<label>Rod name<input class="text-input" name="name" maxlength="48" required pattern="[A-Za-z0-9][A-Za-z0-9 _'\\(\\)+.\\-]*" title="Letters, numbers, spaces and _ ' ( ) + . -" value="${esc(p.name)}" ${profile ? "readonly" : ""}></label>
      <label>Minigame<select class="text-input" name="minigame_type"><option value="standard">Standard</option><option value="custom" ${p.minigame_type === "custom" ? "selected" : ""}>Custom (not supported yet)</option></select></label>
      <label>Custom minigame name<input class="text-input" name="minigame_name" value="${esc(p.minigame_name)}"></label>
      <label>Rod uses shake<input type="checkbox" name="shake_required" ${p.shake_required ? "checked" : ""}></label>`,
  });
  if (!answer) return;
  await act("save_rod_profile", { ...p, ...answer, name: answer.name.trim(), is_new: !profile });
  reload();
}

/* ---- calibration wizard ---- */
const STEPS = [
  { group: "1. Cast meter", key: "cast", kind: "region", name: "cast", title: "Box the cast meter area", text: "Find the moment you were charging a cast. Drag a box around the whole cast meter, with a little space around it." },
  { group: "1. Cast meter", key: "cast", kind: "colour", name: "cast_target", zoom: "cast", title: "Pick the green zone colour", text: "Drag a tiny box inside the green (perfect) zone of the meter. Include only green." },
  { group: "1. Cast meter", key: "cast", kind: "colour", name: "cast_indicator", zoom: "cast", title: "Pick the colour that rises", text: "Drag a tiny box inside the fill (or marker) that moves up the meter towards the green zone." },
  { group: "2. Shake", key: "shake", shake: true, kind: "region", name: "shake", title: "Box where shake buttons appear", text: "Find a moment with a shake button showing. Drag a large box covering every place the button can pop up. It does not always appear: if yours never did, press Skip and fishing still works, without clicking shake buttons." },
  { group: "2. Shake", key: "shake", shake: true, kind: "template", name: "shake", title: "Box one shake button", text: "Drag a tight box around the shake button itself." },
  { group: "3. Reel", key: "reel", reel: true, kind: "region", name: "reel", title: "Box the reel bar", text: "Find a moment in the reeling minigame. Drag a box around the whole horizontal bar." },
  { group: "3. Reel", key: "reel", reel: true, kind: "colour", name: "reel_rectangle", zoom: "reel", title: "Pick the white bar colour", text: "Choose a picture where the fish is inside your bar, so the bar is white, not red. Drag a small box inside it and avoid the fish icon." },
  { group: "3. Reel", key: "reel", reel: true, kind: "colour", name: "reel_target", zoom: "reel", title: "Pick the fish colour", text: "Drag a tiny box inside the fish marker you have to follow." },
  { group: "4. Progress", key: "progress", reel: true, kind: "region", name: "progress", title: "Box the progress bar", text: "Drag a box around the whole progress bar under the reel, including the empty part." },
  { group: "4. Progress", key: "progress", reel: true, kind: "colour", name: "progress_fill", zoom: "progress", title: "Pick the progress fill colour", text: "Drag a tiny box inside the filled part of the progress bar." },
  { group: "5. Catch message", key: "catch", kind: "template", name: "catch", title: "Box the words “You caught”", text: "Find the moment you landed a fish. Drag a tight box around just the words that are the same every time, such as “You caught”. Leave out the fish name and weight. The whole screen is searched, so the message can appear anywhere." },
];
let wizard = null;
const stepShown = s => (!s.shake || wizard.status.shake) && (!s.reel || wizard.status.reel);
const stepDone = s => wizard.status[s.kind === "region" ? "regions" : s.kind === "colour" ? "colours" : "templates"].includes(s.name);
const stepNeeded = s => stepShown(s) && !s.optional && !stepDone(s);

async function openCalibration(group) {
  const result = await act("calibration_status");
  if (!result.ok) return;
  if (result.value.custom) { toast(`${result.value.rod} has a custom minigame, which is not supported yet.`); return; }
  wizard = { status: result.value, index: 0, image: null, drag: null, box: null, saving: false, timer: 0 };
  const wanted = STEPS.findIndex(s => s.key === group && stepShown(s));
  const unfinished = STEPS.findIndex(stepNeeded);
  wizard.index = wanted >= 0 ? wanted : Math.max(0, unfinished);
  $("calibration-modal").hidden = false;
  say("");
  if (state && !state.robloxFound) say("Roblox is not found, so nothing can be recorded. Open Fisch and keep its window visible, not minimised.", "bad");
  syncClip();
  const picture = await api("calibration_picture");
  const status = await api("calibration_status");
  if (!wizard) return;
  if (status.ok) wizard.status = status.value;
  if (picture.ok && picture.value) showPicture(picture.value);
  else showPicture("");
}
function closeCalibration() {
  if (!wizard) return;
  clearInterval(wizard.timer);
  wizard = null;
  $("calibration-modal").hidden = true;
  api("close_calibration").then(reload);
}
function say(text, cls = "") {
  $("calibration-status").textContent = text;
  $("calibration-status").className = `calibration-status ${cls}`;
}
function renderWizard() {
  const { status, index } = wizard;
  const step = STEPS[index];
  const left = STEPS.filter(s => stepNeeded(s) && !s.shake).length; // shake is optional
  const progress = left ? `${left} step${left === 1 ? "" : "s"} left` : "All required steps done";
  $("calibration-summary").textContent = status.resized
    ? `${status.rod} · ${progress}. The Roblox window changed size, so draw the boxes and button pictures again.`
    : `${status.rod} · ${progress}. Keep the Roblox window the same size.`;
  let group = "", html = "";
  STEPS.forEach((s, i) => {
    if (!stepShown(s)) return;
    if (s.group !== group) { group = s.group; html += `<li class="group">${group}</li>`; }
    html += `<li><button data-step="${i}" class="${i === index ? "current " : ""}${stepDone(s) ? "done" : ""}">${icon("circle-check")}${s.title}</button></li>`;
  });
  $("wizard-steps").innerHTML = html;
  $("wizard-steps").querySelector(".current")?.scrollIntoView({ block: "nearest" });
  $("reel-minigame").checked = status.reel;
  $("step-title").textContent = step.title;
  $("step-text").textContent = step.text;
  $("step-next").textContent = stepDone(step) ? "Next" : "Skip";
  drawPicture();
}
function showPicture(url) {
  const finish = image => {
    if (!wizard) return;
    wizard.image = image;
    $("calibration-canvas").hidden = !image;
    $("canvas-empty").hidden = !!image;
    renderWizard();
  };
  if (!url) return finish(null);
  const image = new Image();
  image.onload = () => finish(image);
  image.src = url;
}
/* Colour and template steps zoom in on the area boxed earlier. */
function viewArea() {
  const step = STEPS[wizard.index];
  const box = step.zoom && wizard.status.boxes[step.zoom];
  if (!box) return { x: 0, y: 0, width: 1, height: 1 };
  const padX = box.width * .08, padY = box.height * .3;
  const x = Math.max(0, box.x - padX), y = Math.max(0, box.y - padY);
  return { x, y, width: Math.min(1 - x, box.width + 2 * padX), height: Math.min(1 - y, box.height + 2 * padY) };
}
function drawPicture() {
  const { image } = wizard;
  if (!image) return;
  const canvas = $("calibration-canvas"), ctx = canvas.getContext("2d"), view = viewArea();
  const holder = canvas.parentElement;
  const sw = view.width * image.naturalWidth, sh = view.height * image.naturalHeight;
  const zoom = Math.min((holder.clientWidth - 16) / sw, (holder.clientHeight - 16) / sh);
  canvas.width = Math.max(1, Math.round(sw * zoom));
  canvas.height = Math.max(1, Math.round(sh * zoom));
  ctx.imageSmoothingEnabled = zoom < 1;
  ctx.drawImage(image, view.x * image.naturalWidth, view.y * image.naturalHeight, sw, sh, 0, 0, canvas.width, canvas.height);
  const b = wizard.box;
  if (b) {
    ctx.fillStyle = "rgba(168,85,247,.18)";
    ctx.strokeStyle = "#d8b4fe";
    ctx.lineWidth = 2;
    ctx.fillRect(b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0);
    ctx.strokeRect(b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0);
  }
}
function canvasPoint(e) {
  const c = $("calibration-canvas"), r = c.getBoundingClientRect();
  return { x: Math.max(0, Math.min(c.width, (e.clientX - r.left) * c.width / r.width)), y: Math.max(0, Math.min(c.height, (e.clientY - r.top) * c.height / r.height)) };
}
async function saveBox() {
  const canvas = $("calibration-canvas"), b = wizard.box, view = viewArea(), step = STEPS[wizard.index];
  const x = Math.min(b.x0, b.x1) / canvas.width, y = Math.min(b.y0, b.y1) / canvas.height;
  const width = Math.abs(b.x1 - b.x0) / canvas.width, height = Math.abs(b.y1 - b.y0) / canvas.height;
  if (width * canvas.width < 5 || height * canvas.height < 5) { wizard.box = null; drawPicture(); return; }
  const rect = { x: view.x + x * view.width, y: view.y + y * view.height };
  rect.width = Math.min(1 - rect.x, width * view.width);
  rect.height = Math.min(1 - rect.y, height * view.height);
  wizard.saving = true;
  const saved = await api(`save_calibration_${step.kind}`, step.name, rect);
  const status = saved.ok ? await api("calibration_status") : saved;
  if (!wizard) return;
  wizard.saving = false;
  wizard.box = null;
  if (!status.ok) { say(status.error, "bad"); drawPicture(); return; }
  wizard.status = status.value;
  const ignored = saved.value?.sceneryIgnored;
  say(`Saved: ${step.title.toLowerCase()}.${ignored ? ` Moving scenery in ${ignored}% of the box will be ignored.` : ""}`, "good");
  move(1);
}
function move(direction) {
  let i = wizard.index;
  do { i += direction; } while (STEPS[i] && !stepShown(STEPS[i]));
  if (STEPS[i]) wizard.index = i;
  wizard.box = null;
  if (!STEPS.some(stepNeeded)) {
    const problem = wizard.status.problems[0];
    if (problem) say(problem, "bad");
    else say("All required steps are saved. Press Done, then Test Detectors.", "good");
  }
  renderWizard();
}
function syncClip() {
  const clip = wizard.status.clip, slider = $("clip-slider");
  for (const id of ["record-short", "record-long", "freeze"]) $(id).disabled = clip.recording;
  $("record-stop").hidden = !clip.recording;
  $("check-recording").hidden = clip.recording || !clip.frames;
  slider.hidden = $("clip-back").hidden = $("clip-forward").hidden = clip.recording || !clip.frames;
  slider.max = Math.max(0, clip.frames - 1);
  $("clip-label").textContent = clip.recording ? `Recording… ${clip.secondsLeft}s. Play in Roblox now.` : clip.frames ? "Slide to this step's moment" : "";
}
async function record(seconds) {
  const started = await api("record_clip", seconds);
  if (!started.ok) { say(started.error, "bad"); return; }
  say("");
  showPicture(""); // the old picture can no longer be drawn on
  wizard.status.clip = { recording: true, frames: 0, secondsLeft: seconds };
  syncClip();
  clearInterval(wizard.timer);
  wizard.timer = setInterval(async () => {
    const result = await api("calibration_status");
    if (!wizard || !result.ok) return;
    wizard.status = result.value;
    syncClip();
    if (result.value.clip.recording) return;
    clearInterval(wizard.timer);
    const frames = result.value.clip.frames;
    if (!frames) { say("Nothing was recorded. Roblox has to be the window in front: press Record, click into Roblox if it does not switch by itself, and play there.", "bad"); return; }
    $("clip-slider").value = frames - 1;
    pickFrame(frames - 1);
    say("Recording finished. Slide to this step's moment, or use the arrows for one picture at a time.", "good");
  }, 500);
}
let pickWanted = null, picking = false;
async function pickFrame(index) {
  pickWanted = index;
  if (picking) return;
  picking = true;
  while (pickWanted !== null && wizard) {
    const next = pickWanted;
    pickWanted = null;
    const result = await api("clip_frame", next);
    if (result.ok) showPicture(result.value);
    else say(result.error, "bad");
  }
  picking = false;
}
$("record-short").onclick = () => record(8);
$("record-long").onclick = () => record(60);
function nudge(by) {
  const slider = $("clip-slider");
  slider.value = Number(slider.value) + by; // the slider keeps it in range
  pickFrame(Number(slider.value));
}
$("clip-back").onclick = () => nudge(-1);
$("clip-forward").onclick = () => nudge(1);
$("check-recording").onclick = async () => {
  const button = $("check-recording");
  button.disabled = true;
  say("Checking every picture. This can take a little while…");
  const result = await api("check_recording");
  button.disabled = false;
  if (!wizard) return;
  if (!result.ok) { say(result.error, "bad"); return; }
  say("");
  const rows = result.value.rows.map(r => `<div class="setting-row"><strong>${esc(r.name)}</strong><span class="${r.seen ? "good" : "bad"}">${esc(r.summary)}</span></div>`).join("");
  const warnings = result.value.warnings.map(w => `<p class="message">${esc(w)}</p>`).join("");
  dialog({ title: "Recording check", body: `${rows}${warnings}<p class="note">“Seen” means the detector found it in at least one recorded picture. Nothing was clicked. Copy report includes these results.</p>`, cancel: "" });
};
$("reel-minigame").onchange = async e => {
  await api("set_reel_minigame", e.target.checked);
  const status = await api("calibration_status");
  if (!wizard || !status.ok) return;
  wizard.status = status.value;
  if (!stepShown(STEPS[wizard.index])) wizard.index = Math.max(0, STEPS.findIndex(stepNeeded));
  renderWizard();
};
$("record-stop").onclick = () => api("stop_clip");
$("freeze").onclick = async () => {
  const result = await api("freeze_picture");
  if (result.ok) { showPicture(result.value); say("Picture frozen."); } else say(result.error, "bad");
};
$("clip-slider").oninput = e => pickFrame(Number(e.target.value));
$("calibration-close").onclick = closeCalibration;
$("step-back").onclick = () => move(-1);
$("step-next").onclick = () => move(1);
$("wizard-steps").onclick = e => {
  const b = e.target.closest("[data-step]");
  if (!b) return;
  wizard.index = Number(b.dataset.step);
  wizard.box = null;
  say("");
  renderWizard();
};
const canvas = $("calibration-canvas");
canvas.addEventListener("pointerdown", e => {
  if (!wizard?.image || wizard.saving) return;
  const p = canvasPoint(e);
  wizard.drag = true;
  wizard.box = { x0: p.x, y0: p.y, x1: p.x, y1: p.y };
  canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener("pointermove", e => {
  if (!wizard?.drag) return;
  const p = canvasPoint(e);
  wizard.box.x1 = p.x;
  wizard.box.y1 = p.y;
  drawPicture();
});
canvas.addEventListener("pointerup", () => {
  if (!wizard?.drag) return;
  wizard.drag = false;
  saveBox();
});

/* ---- start ---- */
let started = false;
async function start() {
  if (started || !window.pywebview?.api?.get_state) return;
  started = true;
  await loadWorkspace();
  await refresh();
  if (state) $("version-status").textContent = `v${state.version} • Check for updates`;
  setInterval(() => { if (!refreshing) refresh(); }, 800);
  checkUpdates(true);
}
addEventListener("pywebviewready", start);
start();
