# Optional automation planning rules

This module adds deterministic, unit-tested planning logic only. It does not claim to perform in-game interactions.

- Aquarium: hourly due-time calculation; unknown/rolled-back clocks fail closed.
- Totems: allowlist, inventory, weather and day/night conditions must match.
- Potions: explicit allowlist, inventory-only use, active-duration awareness, maximum uses; purchases are blocked.
- Appraisal: at least one explicit goal, selected-fish identity must remain stable, unknown result values stop, and goal completion stops further rerolls.
- Treasure appraisal: explicit enablement, target multiplier, maximum attempts and currency cap; reaching any stop condition prevents another attempt.
- Weather: require consecutive confident screen-derived readings.
- Reconnect: opt-in, bounded exponential backoff and a maximum attempt count.

The UI/game adapter still needs to supply verified visible readings and call `authorize_planned_transaction` immediately before each paid or consuming action. This shared gate now requires both a READY planner decision and the feature's explicit enablement, known currency/item costs, configured per-action and session limits, and confirmation policy. The gate is unit-tested, but no optional feature is promoted to a working game automation until its adapter actually calls the gate, visibly verifies the result, accounts for confirmed usage, and passes live Fisch validation. These remain planning primitives, not completed game automations.


The combined authorization call also requires the caller to pass the current `AutomationPreferences.is_active(feature)` result as `automation_enabled`. This keeps the user's main feature toggle and Pause All authoritative in addition to the separate spending-protection switch. The game adapter must still perform the authorization immediately before the visible transaction and persist only visibly confirmed usage.


## Visible transaction execution bridge

`fisch_transaction_adapter.VisibleTransactionExecutor` is the shared execution boundary for future feature-specific adapters. It serializes actions, reads a fresh observation, evaluates the planner, calls the shared authorization gate with the current feature-enabled state (including Pause All), checks the configured costs and explicit confirmation, performs a final foreground/window safety check, and invokes the visible action callback. It records usage only if the post-action screen check returns an exact positive boolean. Unknown results and exceptions are never automatically retried.

Automated tests cover disabled/paused state, unknown costs, missing confirmation, failed foreground checks, unverified results, interrupted actions, and session-budget exhaustion.

This is an execution primitive, not a finished Aquarium/Totem/Potion/Appraiser game adapter. Each feature still needs its own screen recognizer, state revalidation, action mapping, visible success/failure templates, and live Fisch tests. Keep those UI toggles unavailable until the entire feature-specific path is implemented.


## Feature-specific adapters

`fisch_optional_automations.FischOptionalAutomationAdapters` now provides protected execution paths for:
- Aquarium feeding: hourly due-time check and one already-owned food item; no automatic food purchases.
- Totem use: one explicitly selected allowlisted totem, with visible weather/day-night/inventory conditions and a one-item transaction budget.
- Potion use: one allowlisted potion already in inventory, with active-duration detection; purchases are rejected.
- Fish Appraiser: stable selected-fish identity, known fee, explicit goal status, attempt cap and currency cap.
- Treasure Appraiser: known target/result/fee, attempt cap and currency cap; stop immediately when the target is reached.

These wrappers use the shared visible transaction executor and are covered by deterministic tests. They are not yet live UI/game adapters: their observation, input and result-verification callbacks must be supplied by dedicated calibrated screen recognition. Until those callbacks exist and pass live tests, the associated UI actions must remain locked.


## Calibrated visual-to-transaction bridge

`fisch_optional_visuals.OptionalAutomationVisualProfile` now stores user-captured local templates for each workflow's pre-action checkpoints and post-action result. `fisch_optional_workflows.OptionalWorkflowTransactionBridge` binds those visual checks to the five `FischOptionalAutomationAdapters` entrypoints and the shared `VisibleTransactionExecutor`.

The bridge refuses to act when a pre-action checkpoint is missing, when a stale success/result template is already visible, when the semantic reader does not return a current dictionary, when confirmation/feature enablement is absent, or when the post-action result is not visibly confirmed. It never interprets pixels as currency, inventory count, item identity, fish identity or appraisal values by itself.

The five workflows remain locked in the UI because feature-specific semantic readers (inventory/weather/time/potion duration/fish attributes/multipliers), live input mappings and real-game result templates are still required. A callback interface is not a substitute for those implementations or live tests.


The desktop shell exposes a bridge configurator that supplies the current captured frame, checks Roblox foreground focus and Pause All, and uses `AutomationPreferences.is_active(feature)` for the final feature-enabled gate. It intentionally requires an explicit semantic reader and per-feature input callbacks; the app does not provide placeholder callbacks or unlock any optional action without them.
