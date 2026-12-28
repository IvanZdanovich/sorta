# Hypothesis properties, pyright strict, and Ruff rules

HYPOTHESIS_PROPERTY_FOR_EVERY_RULE_OVER_ALL_INPUTS — Good rules are a round trip, a total never below zero, and a bad value always refused.
Wrong: write only examples. You test the cases you thought of: seven agents of seven did.
Check: each checked record and each total has a Hypothesis property.
Why: seven agents of seven wrote only examples. In a study of 40 projects, one property found about 50 times as many seeded bugs as one unit test.

PYRIGHT_STRICT_AND_RUFF_ASYNC_B_BLE_C417_DTZ_S101 — Turn `S101` off for tests; it finds an `assert` used as a check, which `python -O` removes.
Wrong: keep Ruff's defaults. They report 1 of 16 seeded mistakes in plain code, against 3 with these rules.
Check: Run pyright and Ruff with the settings above, and confirm both report nothing.
Why: strict mode reports a `match` that misses a state. The rules are `ASYNC`, `B`, `BLE`, `C417`, `DTZ`, and `S101`.
