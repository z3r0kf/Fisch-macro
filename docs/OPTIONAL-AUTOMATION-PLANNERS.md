# Optional automation planning rules

This module adds deterministic, unit-tested planning logic only. It does not claim to perform in-game interactions.

- Aquarium: hourly due-time calculation; unknown/rolled-back clocks fail closed.
- Totems: allowlist, inventory, weather and day/night conditions must match.
- Potions: explicit allowlist, inventory-only use, active-duration awareness, maximum uses; purchases are blocked.
- Appraisal: at least one explicit goal, selected-fish identity must remain stable, unknown result values stop, and goal completion stops further rerolls.
- Treasure appraisal: explicit enablement, target multiplier, maximum attempts and currency cap; reaching any stop condition prevents another attempt.
- Weather: require consecutive confident screen-derived readings.
- Reconnect: opt-in, bounded exponential backoff and a maximum attempt count.

The UI/game adapter still needs to supply verified visible readings and call the spending/item transaction guard before each paid or consuming action. Until that integration and live Fisch validation exist, these are planning primitives, not completed game automations.
