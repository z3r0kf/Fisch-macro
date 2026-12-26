# Automation safety contract

All five potentially costly Fisch automations (Aquarium, Totems, Potions, Appraisal and Treasure Appraisal) are independent features and default OFF. Each has a separate per-action currency cap, persistent budget-period currency cap, per-action item cap, persistent budget-period item cap, and confirmation requirement.

The transaction guard is fail-closed:
- An action is blocked while its feature is off.
- Both the currency-cost estimate and item-count estimate must be explicitly supplied, including an explicit zero when that resource is not used; omitted/unknown estimates are rejected.
- A zero/unknown budget blocks any non-zero spend or item consumption.
- Per-action and persistent budget-period limits are checked before every transaction.
- Explicit confirmation is required by default.
- Usage counters persist across application restarts and are reset only through an explicit user action. Budget-period usage is incremented only after the caller positively verifies the transaction in the visible game UI.
- Turning a feature off blocks the next transaction; callers must also cancel queued work.
- Invalid or unknown cost estimates are rejected, not treated as free.

The guard is a reusable policy layer, not a claim that in-game Aquarium/Totem/Potion/Appraisal workflows have been implemented. A feature must call `authorize` immediately before each visible action and `record_confirmed_transaction` only after observing the game's result. No game-specific transaction automation is enabled by this change.
