# Zero Client — capability matrix

Last audited: 2026-12-27  
Branch: `rebuild/zero-client-desktop`

This matrix is intentionally conservative. "Implemented" means the application has a code path and automated coverage; it does not mean Fisch gameplay has been validated. No feature is considered live-game supported until it passes the manual trial matrix in `LIVE-FISCH-TEST-CHECKLIST.md`.

| Area | Current status | What is actually present | Release gate / limitation |
|---|---|---|---|
| Windows desktop shell and navigation | Partial | Tk desktop shell, branded UI, navigation, settings drawer, keybinds, logs and statistics surfaces | Complete requested page map, accessibility, responsive layout and real Windows lifecycle checks |
| Screen capture | Implemented for monitoring | MSS capture, monitor selection, region validation, preview and bounded frame queue | Validate mixed DPI, multi-monitor, resize, occlusion, minimization and frozen frames |
| Local capture samples | Implemented | Labelled local PNG + metadata, validation, atomic save and rollback | Build diverse labelled corpus; add delete/export controls and detector benchmarks |
| Calibration and templates | Experimental | Per-rod normalized regions, HSV settings, templates and confidence/stability thresholds | Guided calibration, stale/low-quality rejection, multi-resolution replay tests and measured precision/recall |
| Standard-rod Auto Fishing | Experimental | Guarded state machine, cast charge, optional shake, bite, minigame, reel, progress and catch-confirmation stages | No live Fisch validation yet; do not advertise as reliable or unattended-ready |
| Auto Shake / Auto Reel / Perfect Cast | Experimental | User preferences and engine controls; Auto Reel can leave reel interaction manual | Verify physical UI recognition and control timing in repeated live trials |
| Custom rod minigames | Unsupported | Research catalogue and dedicated handler contract/registry | No dedicated tested handlers registered; no standard-reel fallback is permitted |
| Rod passives | Research-only / experimental | Selected passive timing trackers and runtime metadata | Verify each passive against current game behaviour; unverified values must not alter inputs |
| Auto Aquarium | Unsupported | Hourly reminder only; no game feeding/rebuy automation | Visible-state workflow, allow-list, stock checks, cooldown and spend limits |
| Auto Totems | Unsupported | No active totem-use automation | Reliable day/night/effect recognition, explicit allow-list, cooldown and spend cap |
| Auto Potions | Unsupported | Preference/config surface only | Item recognition, stack/duration checks, explicit opt-in and consumption limits |
| Fish Appraisal | Unsupported | No validated screen-only reroll loop | Read visible fish identity, price and result reliably; strict attempt/spend limits |
| Treasure Appraisal | Unsupported | No validated workflow | Independent UI recognition, target rules and cost caps |
| Weather assistance | Unsupported | No validated weather detector/action workflow | Confidence/source display and no action on uncertain state |
| Disconnect alert / reconnect | Unsupported | No validated disconnect/reconnect flow | Detect disconnect safely; reconnect must be user-configured and disabled by default |
| Discord notifications | Partial | Webhook configuration/client and opt-in catch notification path | Verify delivery, retries, rate limits, secret masking and category controls |
| Statistics and logs | Partial | Session counters, local logging, bounded read-only log viewer and search/filter | Verify persistence/recovery, redaction, export and retention controls |
| Rod profiles | Partial | Local profile CRUD, shake requirement, effective lure speed and custom profile labels | Add complete rod/bait/enchantment/buff stats and recalibration triggers |
| Input safety | Implemented in code; Windows validation pending | Foreground guard, bounded holds, watchdog, ownership tracking, physical keyboard/mouse-button takeover hooks, injected-event filtering, release warnings and close guards | Fresh green CI and real Windows hardware trials are still required |
| Windows executable / installer | Built on prior verified code commit | PyInstaller executable, Inno Setup installer, silent install/uninstall smoke tests | Latest commit `f8ebcb9a477b4eaaf5f4bbc7e168005709ec130c` passed the Windows build and installer smoke workflow on 2026-12-27; clean user-machine install/upgrade/repair/uninstall validation remains outstanding |

## Release decision

**Zero Client is not finished and is not a production-ready Fisch automation client.** Standard fishing remains experimental; custom minigames and auxiliary automations remain unsupported. Fresh GitHub Actions on commit `f8ebcb9a477b4eaaf5f4bbc7e168005709ec130c` passed on 2026-12-27: 281 unit tests (1 skipped), the fishing-engine regression suite (26 tests), the rod-regression workflow, and the Windows executable/installer workflow. The Windows workflow uploaded artifact `ZeroClient-Windows.zip` (artifact ID `17975391927`, SHA-256 `790b74670535d33b7b36d298fd9fa00ef97f0961d47e9776094fd17f527e0ebc`). These results prove CI packaging and automated tests only; they do not prove live Fisch gameplay reliability or real-user Windows lifecycle behaviour.

Release requires:
1. A fresh green full test and Windows packaging run on the latest code.
2. Manual Windows validation of hotkeys, physical takeover, input release, close/retry behaviour, DPI and multi-monitor capture.
3. Repeated live Fisch trials for every feature to be marked supported.
4. A published known-issues list and verified release artifacts/hashes.
