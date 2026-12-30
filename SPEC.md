# Zero Client — Full Product Specification

Build a Windows desktop app called **Zero Client**, a screen-reading auto-fishing macro for Fisch on Roblox. Match the supplied reference screenshot as closely as possible. Every button, switch and menu item must work.

## Technology and safety
- Python + pywebview; UI in HTML/CSS/JavaScript (not Tkinter).
- Screen capture and simulated mouse/keyboard only. No injection or memory reading.
- Frameless window with rounded corners and custom title bar.
- Design canvas 1672×941; scale everything proportionally.

## Visual style
- Dark gaming dashboard, purple on near-black.
- Background #0D0619; cards #170C32; 1px #2E1B5C border; 14px radius.
- Accent #7C3AED; highlight #A855F7; secondary #B4A7D6; success #22E55B.
- Main buttons gradient #8B2CF6 to #5B21D6 with soft purple glow.
- Figtree font, bold white headings.
- Filled purple icons from one set (e.g. Tabler). No emoji except explicitly specified.
- Hover glow on clickable elements only.
- Load logo, mascot, fishing scene and mountains from PNGs in /web/assets. Do not draw them with code.

## Sidebar
- 285px wide, thin purple right border.
- Cartoon monkey logo with big purple sunglasses (digital symbols on lenses) and purple glow. Under it ZERO in large purple italic capitals, CLIENT in white italic.
- Menu items about 50px apart: Dashboard (house), Auto Fishing (hook), Automations (gear + purple number badge), Settings (sliders), Statistics (bar chart), Logs (document), Rod Profiles (rod), Support (?).
- Active item: rounded purple gradient highlight, white icon/text. Inactive: purple icon, lavender text.
- Bottom card: crown, Zero Client, “v1.0.0 • Latest Version”. Click checks for updates; only say Latest Version after a real check.
- Purple mountain silhouette at bottom.

## Header
- “Welcome back, Z3R0F!” large bold, username purple, followed by 👋.
- Subtitle “Ready to catch some legendary fish?” in lavender.
- Thin purple divider fading right; faint diagonal brush strokes behind.
- Top-right purple minimise, maximise, close. Titlebar drags window. Close stops macro first.
- Connected pill with green dot; red Not Found if Roblox not detected; click rescans.
- Fisch button with purple border brings Roblox window forward.

## Statistic cards
Four cards in one row, 110px high, icon left, large value, small label:
1. Fish / Catches Today; compare yesterday with trend arrow; reset at midnight.
2. Clock / Session Time (HH:MM:SS); counts only while fishing.
3. Success Rate = caught ÷ (caught + lost).
4. Zero Rank / Level 1 / >; +1 level per 100 lifetime catches.
Cards 1, 3, 4 open Statistics. No fake values.

## Auto Fishing dashboard panel
- About 70% of row, 325px high.
- Hook icon, Auto Fishing title, “Sit back, relax and let Zero Client do the work!”
- Live status pill: Ready to Fish, Casting, Shaking, Reeling, Paused, Error.
- Bottom-left PNG art: purple sunset over water/hills, fishing rod silhouette and line, fading into card.
- Start Fishing focuses Roblox then starts; clear errors if Roblox missing or calibration incomplete.
- Stop Fishing; disabled until running.
- F6 starts; F7 stops; stop releases mouse button. Pause if Roblox loses focus.
- Divider and right-side Rod Selection dropdown (All Rods; list Rod Profiles).
- Purple switches, on by default: Auto Reel (reel minigame), Auto Cast (cast), Auto Shake (click shake prompts), Auto Catch (detect caught/lost, log and update stats).

## Detector Status panel
- Same height as fishing panel, target icon, All Good green badge only when all five pass; otherwise amber Check Setup.
- Cast Detection, Bite Detection, Reel Detection, Catch Detection, Screen Capture; purple tick=working, red cross=failing, grey=untested.
- Square purple-bordered live preview of reel-bar area.
- Green Detectors Active when running; grey Detectors Idle when stopped.

## Bottom row
Three similarly sized cards, 185px high.

### Quick Actions
Four square tiles:
- Calibrate Screen: overlay to drag boxes around cast bar, shake area, reel bar, then save.
- Test Detectors: run checks and update Detector Status; off-screen detectors stay grey.
- Open Settings.
- View Logs.

### Recent Activity
- View All opens Logs.
- Newest three events, thin dividers, coloured dot, text and relative time (Just now, 2m ago). Green fishing, blue calibration, purple app.

### Promo
- Glowing purple border; monkey mascot left; decorative crown top-right.
- Zero Client; “The ultimate Fisch macro experience.”
- Join our Discord opens DISCORD_URL (variable near top of code).

## Footer
Full-width 54px, thin top line.
- Left purple dot and “Zero Client is ready!”; show actual current status/errors.
- Right chart icon and Running smoothly / Running slow based on capture lag; divider; heart and “Made with ❤️ by Z3R0F” (credit only, not a button).

## Other pages — same visual system, fully functional
- Auto Fishing: start/stop; sliders for cast hold time, shake delay, reel sensitivity, delay between casts.
- Automations: Auto Reel, Cast, Shake, Catch and Auto Equip Rod (press rod hotbar key on start); short explanation each; synced with dashboard; sidebar badge counts enabled switches.
- Settings: username, hotkeys, always on top, reset to default.
- Statistics: catches-per-day chart, caught, lost, success rate, total time.
- Logs: timestamped history, filter, clear, export.
- Rod Profiles: add, edit, duplicate, delete; each stores bar colours, colour tolerance, reel timing.
- Support: setup guide, Discord button, copy logs for bug reports.

## Rules and release requirements
- No fake data. Example numbers/events in the screenshot are illustrative only.
- Settings and stats persist across restart.
- No dead buttons. If something cannot be implemented, report it plainly.
- Build order: dashboard appearance, then pages/buttons, then macro logic (later user instruction supersedes waiting for screenshot comparison: continue without pausing between phases).
- Save this full specification to SPEC.md.
- Maintain PROGRESS.md as a checklist of every page, button, switch and rule. Tick an item only after it has actually been tested.
- Commit as work progresses.
- Fix failing tests/builds and rerun until they pass; never delete/weaken tests to get a pass.
- Generate PNG artwork for logo, mascot, fishing scene, mountains. If generation is unavailable, crop temporary art from supplied screenshot and disclose that.
- Implement real catch/loss tracking and persistence for Catches Today and Success Rate.
- Implement Auto Cast, Auto Catch and Auto Equip Rod.
- Complete all pages and remaining dashboard actions: calibration, detector tests, recent activity, update check, Discord button.
- Remove old Tk host only after all its required services have working replacements.
- Mark anything requiring actual live gameplay as “test in Roblox”.
- Do not force-push, delete branches or merge into main without the user's permission.
- User's Discord invite was not supplied; prompt contained “[PASTE HERE]”. Keep invite configuration unset and report it as required before enabling the link.
- Completion means PROGRESS.md is fully ticked except genuinely user-dependent items, Windows build passes, and user receives a download link plus a precise test list.


## Latest explicit dashboard overrides — 2026-12-27
The following user-provided placement requirements override earlier illustrative sizing and sidebar-brand wording above:
- Canvas is exactly 1672×941; positions are left/top coordinates on `#scale-root`.
- The separate ZERO CLIENT wordmark/text beneath the logo is removed. The supplied logo image is the complete brand artwork.
- Required unmodified PNG files and intrinsic sizes: `web/assets/logo.png` 225×250 at (30,8); `web/assets/mascot.png` 192×177 at (1230,682); `web/assets/fishing-scene.png` 255×229 at (320,420); `web/assets/mountains.png` 280×52 at (3,832). Artwork stays behind text/buttons and must not be stretched or cropped.
- Exact dashboard boxes: Sidebar (0,0,285,887); Footer (0,887,1672,54); stat cards (317,190,305,111), (650,190,305,111), (984,190,305,111), (1320,190,325,111); Auto Fishing (317,328,917,325); Detector Status (1256,328,388,325); Quick Actions (317,674,427,181); Recent Activity (764,674,440,181); Promo (1227,673,418,188); Start Fishing (576,460,255,71); Stop Fishing (576,552,255,61).
- Replace text-symbol icons with the bundled filled Tabler icon set. Remove the MENU and FISCH WORKSPACE labels.
- User's configured Discord invite is `https://discord.gg/wfUGV2Gy5J`.
