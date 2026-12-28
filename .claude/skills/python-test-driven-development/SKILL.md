---
name: python-test-driven-development
description: Use when changing Python code test-first with pytest - fixing a bug, adding a behaviour, or refactoring - including red and green runs, finding covering tests, fakes or mocks, Hypothesis property tests, and mutation checks. Not for deciding what to test; use risk-based-test-planning.
---

# Intent

Produce Python changes where every new test was seen failing for the right reason, the smallest code change makes it pass, and the existing tests still pass.
When entries conflict or none applies, choose the reading that ties the test to the expected behaviour rather than to the current code.

# Steps

FLOW: SPECIFY → LOCATE → FAIL → PASS → REFACTOR → VERIFY ↺ SPECIFY

SPECIFY — Specify the next behaviour in one line, with concrete inputs and expected values taken from the spec, never from the code.
Done when the line exists and each expected value has a source the user or the spec gave. If you write it after reading the code, the expectation copies the code.

LOCATE — Locate the existing tests that cover the code you will touch, by searching the test folder for its function, class, and module names, and run them.
Done when they ran green, or their failures are recorded as present before your change. In one study, giving an agent the tests to check cut regressions from 6.08% to 1.82%, while TDD instructions alone raised them to 9.94%.

FAIL — Fail one new test for the behaviour, run alone with the project's Python: `python references/check_red.py <node id>`, the script under this skill's folder.
Done when it reports RED and the printed reason names the missing behaviour. When the name under test does not exist yet, add a stub that returns `None` and run again. An import error, a setup error, or a mock error is not red.

PASS — Pass the test with the smallest code change, then run it with the covering tests.
Done when all of them pass and no test file changed in this phase. A test edit sends you back to FAIL with the reason stated.

REFACTOR — Refactor code and tests, running the same tests after each edit.
Done when the same set still passes and the new code has no duplication or unclear names. If you skip this, design debt grows with every cycle.

VERIFY — Verify with the full suite and `python references/check_test_doubles.py <test dir>`, the script under this skill's folder.
Done when the suite passes and each double-check finding from this change is fixed or justified. Then return to SPECIFY for the next behaviour.

# References

| Situation                                                             | File                                                            |
| --------------------------------------------------------------------- | --------------------------------------------------------------- |
| The code under test calls storage, another service, or the clock      | `references/fakes-mocks-clocks-and-test-database.md`            |
| A rule must hold for all inputs                                       | `references/hypothesis-properties-and-pinned-examples.md`       |
| Configuring pytest, speeding up runs, or reading coverage and mutants | `references/pytest-strict-config-xdist-coverage-and-mutants.md` |

# Reasoning Principles

EXPECTED_VALUE_FROM_SPEC_BEFORE_READING_CODE — Take it from the issue, the docstring, or the user, and ask when nothing states it.
Wrong: write tests from existing code. They repeat its bugs.
Check: each new test's expected values come from the spec, the issue, or the user, not from running the code.
Why: across 13 models given buggy code, tests that asserted the bug outnumbered exposing tests, 138 to 104. With a docstring in place of the code, exposing tests rose to 187.

ONE_BEHAVIOUR_PER_RED_GREEN_CYCLE — Write one new test, then the smallest code change that passes it.
Wrong: an agent does TDD in large steps. It may do harm: such agents touched more files and broke more tests.
Check: each cycle added one test.
Why: in a study of 39 professionals, short cycles of even length predicted the quality gains, and writing the test first or last did not. Agents doing TDD in large steps touched more files and broke more tests.

RED_TEST_FIXED_IN_PRODUCTION_CODE_NOT_TEST — When the test itself is wrong, fix it in a separate step and state why.
Wrong: loosen a test in the same edit as the code. It proves nothing. Frontier models have been measured editing tests and scoring code to make them pass.
Check: no assertion, skip, xfail, or snapshot changed in the edit that turned a test green.

SNAPSHOT_UPDATE_IS_TEST_EDIT_WITH_REASON — syrupy's `--snapshot-update` and inline-snapshot's fix mode rewrite what a test expects.
Wrong: run them without review. They record the regression as the new truth.
Check: each updated snapshot has a stated reason.

SPIKE_WITHOUT_TESTS_DELETED_KEPT_PART_REBUILT_TEST_FIRST — This is a practitioner default, not a measured rule.
Wrong: keep spike code as it is. No red run ever checked it.
Check: no spike code is in the change.

UNTESTED_CODE_PINNED_THROUGH_PUBLIC_API_BEFORE_REFACTOR — This is a practitioner default; mark pinned values you know are wrong.
Wrong: skip these tests. A refactor has no signal, and tests written afterwards describe the new code, bugs included.
Check: the pinning tests passed before the first edit.

TEST_THROUGH_PUBLIC_API_NOT_PRIVATE_HELPER_PATCH — Use real objects or fakes, built by the real constructor.
Wrong: patch private helpers. Such a refactor can break tests.
Check: Run `python references/check_test_doubles.py <test dir>` and confirm no PRIVATE_PATCH line comes from this change.
Why: on a seeded order service, a refactor that kept behaviour broke 0 of 25 tests that used fakes, and 9 of 25 that patched.

NEW_TEST_BY_NODE_ID_THEN_COVERING_TESTS — The full suite still has to run before done.
Wrong: run the whole suite instead. Collecting it alone took 15 seconds before any test ran.
Check: red and green were run by node id.
Why: on SQLAlchemy's 38,856 tests, one node id ran in 0.22 seconds, and collecting the suite alone took 15 seconds.

FULL_SUITE_RUN_BEFORE_DONE — Run it in parallel when it is large.
Wrong: run only the covering tests you searched for. You can miss some: a search misses fixtures, dynamic imports, and string references.
Check: the full suite passed after the last edit.
Why: on SQLAlchemy, 16 workers ran the full suite in 134 seconds, against 0.22 for one test.

# Output Shape

REPORT_RED_REASON_AND_GREEN_SUMMARY_PER_NEW_TEST — The two lines are evidence of the failure and the pass.
Wrong: only claim that a test failed first. Nobody can check it.
Check: both lines are quoted for each new test.

TEST_EDITS_LISTED_APART_WITH_REASONS — This covers an existing test, an assertion, a skip, and a snapshot.
Wrong: leave it out. A reviewer cannot tell a corrected test from a weakened one.
Check: every edit to a test is in the list.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
FAIL_CHECK — Verify each new test has a recorded RED run whose reason names the missing behaviour.
LOCATE_CHECK — Confirm the covering tests ran before the first edit and after the last one.
