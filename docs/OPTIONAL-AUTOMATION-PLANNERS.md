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
