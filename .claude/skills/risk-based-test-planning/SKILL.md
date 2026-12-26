---
name: risk-based-test-planning
description: Use when deciding what to test and how much, while writing or reviewing code - tests where a bug is likely or costly, logic and edge cases test-first, and no tests that only restate the code. Not for the test-first cycle itself; use python-test-driven-development.
---

# Intent

Produce the fewest tests that would catch the bugs most likely to happen and most costly to miss. When entries conflict or none applies, choose the test a user's failure would have needed.

# Reasoning Principles

TEST_WHERE_BUGS_COST — Test where a bug is likely or costly: branching logic, parsing, money, data loss, security, and code that crosses a boundary.
Tests belong where they can catch a bug. If you spend them on glue and getters, they slow every change and catch nothing. The cost is a coverage number that stays below a round figure.

WRITE_LOGIC_TEST_FIRST — Write the test first for logic with a known expected result, such as a parser, a rule, or a bug being fixed.
The failing test proves it can fail. If you fix a bug without one, it comes back. For exploratory or wiring code, write the test once the shape settles.

TEST_THROUGH_PUBLIC_SURFACE — Test through the module's public surface, and leave its private helpers untested on their own.
Tests on the public surface survive a refactor that keeps behaviour. If you test internals, the tests break on every such refactor, so they cost more than they find.

MOCK_ONLY_FOREIGN_BOUNDARIES — Mock only what the project does not own, such as a network service, a clock, or a paid API.
Use the real collaborator, or a small fake built on its interface. If you mock a collaborator the project owns, you hide the bugs between the two.

PREFER_END_TO_END_TESTS — Prefer one end-to-end test of the main path to many unit tests of its wiring.
It catches what the units miss, the parts not fitting together. Add one end-to-end test per main path, not per option.

DELETE_TESTS_THAT_RESTATE — Delete a test that restates the code, such as one asserting a constant equals itself or a mock was called.
Such a test cannot tell a right value from a wrong one. If you keep it, it fails on every change. The cost is a lower count of tests.

FIX_OR_DELETE_FLAKY — Fix a flaky test at once, or delete it and note the gap.
A flaky test fails at random. If you leave it, everyone learns to rerun until green, which hides the real failures too.

# Output Shape

NAME_TESTS_BY_BEHAVIOUR — Name each test by the behaviour it guards, such as `test_empty_tag_list_matches_everything`.
A failing test then says what broke without opening it. If you use a name like `test_query_2`, the reader must open its body.

# Validation

TEST_WHERE_BUGS_COST_CHECK — Confirm each new test guards a branch, an edge case, a boundary, or a past bug.
DELETE_TESTS_THAT_RESTATE_CHECK — Confirm no new test asserts only what the code it tests states literally.
WRITE_LOGIC_TEST_FIRST_CHECK — Confirm a bug fix ships with a test that fails without the fix.
