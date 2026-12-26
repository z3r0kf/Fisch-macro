# Zero Client — Recent User Requests Acceptance Checklist

This checklist consolidates the user's latest approved design and AI decisions. It is an implementation/QA tracker, not a claim that these features are already implemented.

## Brand and mascot
- [ ] Dark black / purple visual theme throughout.
- [ ] Use the exact simple monkey-with-sunglasses reference selected by the user (the top-left reference image from the earlier image group).
- [ ] Preserve that mascot design; change its frown to a friendly smile.
- [ ] Do not substitute a geometric, detailed, or unrelated monkey.
- [ ] Mascot is clickable and opens the assistant chat.

## Main application navigation
- [ ] Dashboard.
- [ ] Automations.
- [ ] Capture.
- [ ] Settings.
- [ ] Statistics.
- [ ] Logs.
- [ ] Rod profiles.
- [ ] Main navigation remains clean and usable at supported window sizes.

## Right-side settings/account drawer
- [ ] Compact three-line menu icon in the top-right.
- [ ] Drawer slides in from the right, with rounded corners, smooth motion, dark surfaces, purple highlights, and clean spacing.
- [ ] Close button, Escape, and outside click close the drawer where practical.
- [ ] Keybinds section.
- [ ] Account section.
- [ ] Discord connection status (do not fake a connection).
- [ ] Account information (do not fabricate account data).
- [ ] Check for updates.
- [ ] Community server link remains a placeholder until the official URL is supplied.
- [ ] Support entry.

## Keybinds and automation controls
- [ ] Start/Stop — F6 default.
- [ ] Emergency stop — F7 default.
- [ ] Pause all.
- [ ] Toggle Auto Fishing.
- [ ] Toggle Auto Reel.
- [ ] Toggle Perfect Cast.
- [ ] Bindings are configurable, persisted, and conflict-checked.
- [ ] F7 emergency stop has highest priority.
- [ ] All automations default OFF; no automation starts on app launch.
- [ ] Until an automation exists, its control is visibly marked planned/not implemented and cannot imply it is running.
- [ ] F6 must not label screen monitoring as fishing automation. If connected to monitoring temporarily, label that action accurately.

## Mascot AI assistant
- [ ] Clicking the mascot opens an in-app chat.
- [ ] General-purpose answers, not limited to Fisch.
- [ ] Web research for current/factual questions, with useful source links/citations.
- [ ] Friendly conversational follow-ups and transparent uncertainty.
- [ ] AI is optional; the rest of Zero Client works without it.
- [ ] First-run setup offers: configure the user's own API key, or skip for now.
- [ ] If skipped or unconfigured, chat clearly explains that AI is disabled and how to configure it later; never fake responses.
- [ ] Provider/API-key setup must be implemented before presenting an active key-entry workflow.
- [ ] Never bundle, hardcode, commit, or log an API key.
- [ ] Store configured secrets in a secure OS credential store where practical; allow the user to change/remove the key.
- [ ] Clearly disclose possible provider usage charges; a ChatGPT subscription does not automatically include API credits.
- [ ] Do not claim local AI or web search is available unless implemented and tested.

## Accuracy and release quality
- [ ] Keep screen monitoring, Fisch recognition, input automation, and AI as separate capabilities with honest status labels.
- [ ] Do not claim features are implemented merely because they appear in a design spec.
- [ ] Run Python compilation and unit tests.
- [ ] Run the Windows executable build in CI.
- [ ] Test first-run AI skip, invalid key, valid key, secret redaction, and key removal before marking AI setup complete.
- [ ] Test drawer interactions, keybind conflicts/persistence, F7 priority, and no-auto-start.
