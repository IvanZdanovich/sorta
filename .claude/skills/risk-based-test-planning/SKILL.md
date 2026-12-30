---
name: risk-based-test-planning
description: Use when deciding what to test and how much, while writing or reviewing code - tests where a bug is likely or costly, logic and edge cases test-first, and no tests that only restate the code. Not for the test-first cycle itself; use python-test-driven-development.
---

# Intent

Produce the fewest tests that would catch the bugs most likely to happen and most costly to miss. When entries conflict or none applies, choose the test a user's failure would have needed.

# Reasoning Principles

TESTS_ON_BRANCHING_PARSING_MONEY_DATA_LOSS_AND_SECURITY — Tests belong where a bug is likely or costly, including code that crosses a boundary, even at low coverage.
Wrong: spend them on glue and getters. They slow every change and catch nothing.
Check: each new test guards a branch, an edge case, a boundary, or a past bug.

FAILING_TEST_FIRST_FOR_KNOWN_RESULT_LOGIC_AND_BUG_FIXES — This fits a parser or a rule; for exploratory or wiring code, test once the shape settles.
Wrong: fix a bug without one. It comes back.
Check: a bug fix ships with a test that fails without the fix.

TEST_PUBLIC_SURFACE_NOT_PRIVATE_HELPERS — Such tests survive a refactor that keeps behaviour.
Wrong: test internals. The tests break on every such refactor, so they cost more than they find.
Check: no test imports or calls a private helper.

MOCK_ONLY_FOREIGN_NETWORK_CLOCK_OR_PAID_API — For what the project owns, use the real collaborator or a small fake built on its interface.
Wrong: mock a collaborator the project owns. You hide the bugs between the two.
Check: every mock stands for something the project does not own.

ONE_END_TO_END_TEST_PER_MAIN_PATH_OVER_WIRING_UNIT_TESTS — It catches parts that do not fit together.
Wrong: write many unit tests of the wiring, or one end-to-end test per option. The units pass while the parts do not fit.
Check: each main path has one end-to-end test.

EXPECTED_VALUE_IS_LITERAL_NOT_COMPUTED_BY_TESTED_CODE — Write it by hand, or take it from a checked example.
Wrong: `expected = build_query(tag)`, then assert that `build_query(tag)` equals it. Both sides share the bug, so the test always passes.
Check: no expected value comes from the tested function or a helper it uses.

SCRIPT_OR_CONFIG_TESTED_BY_ITS_EFFECT_NOT_ITS_TEXT — Run it on a small input, and assert its output, files, or exit code.
Wrong: assert that the script contains a certain line. The line is there, and the script still fails when it runs.
Check: no test searches the source text of a script or config for the behaviour it should have.

DELETE_TEST_THAT_RESTATES_CODE — It asserts that a constant equals itself or that a mock was called, so it cannot tell right from wrong.
Wrong: keep it. It fails on every change.
Check: no new test asserts only what the code it tests states literally.

FLAKY_TEST_FIXED_OR_DELETED_AT_ONCE — A flaky test fails at random; if you delete it, note the gap.
Wrong: leave it. Everyone learns to rerun until green, which hides the real failures too.
Check: no test is retried or skipped as flaky without a fix or a noted gap.

TEST_WAITS_FOR_CONDITION_WITH_TIMEOUT_NOT_FIXED_SLEEP — Check the state again on each try until it holds or the time runs out.
Wrong: `sleep(500)` before the assertion. It fails on a busy CI machine and wastes time on a fast one.
Check: each fixed wait left in a test has a comment that says which known interval it covers.

# Output Shape

TEST_NAME_STATES_GUARDED_BEHAVIOUR — `test_empty_tag_list_matches_everything` says what broke without opening the test.
Wrong: use a name like `test_query_2`. The reader must open its body.
Check: each test name tells which behaviour failed.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
