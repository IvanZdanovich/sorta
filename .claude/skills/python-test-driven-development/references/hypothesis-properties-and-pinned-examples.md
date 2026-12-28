# Hypothesis properties and pinned examples

HYPOTHESIS_PROPERTY_FOR_EVERY_RULE_OVER_ALL_INPUTS — It fits totals, round trips, and all-or-nothing updates.
Wrong: write only examples. You can miss faults.
Check: each such rule has a property.
Why: in a published study, the average property found about 50 times as many small seeded bugs as the average unit test. In a probe, 25 examples missed a 99-unit cap that one property caught in 10 of 10 seeds.

EDGE_CASE_PINNED_WITH_HYPOTHESIS_EXAMPLE_DECORATOR — Add `@example` for each case that a property finds or that you already know.
Wrong: rely on replay from the local `.hypothesis` folder. A fresh CI checkout does not have it.
Check: every property failure found during the change is pinned with `@example`.
Why: a fault that needed a narrow input was found in only 4 of 10 seeds at 200 examples. Only 5% of real property tests use `@example`.
