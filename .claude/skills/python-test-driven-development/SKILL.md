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

# Reasoning Principles

WRITE_EXPECTATION_FROM_SPEC — Write the expected values from the issue, the docstring, or the user before you read the implementation.
With a docstring in place of the code, tests that exposed bugs rose to 187. If you write tests from existing code, they repeat its bugs. Across 13 models given buggy code, tests that asserted the bug outnumbered exposing tests, 138 to 104. The cost is asking the user when nothing states the expected value.

KEEP_ONE_BEHAVIOUR_PER_CYCLE — Keep each cycle to one behaviour: one new test, then the smallest code change that passes it.
In a study of 39 professionals, short cycles of even length predicted the quality gains, and writing the test first or last did not. If an agent does TDD in large steps, it may do harm: such agents touched more files and broke more tests. The cost is more runs per feature.

CHANGE_CODE_TO_GO_GREEN — Change the production code, not the test, to turn a red test green.
When the test itself is wrong, fix it in a separate step and state why. If you loosen a test in the same edit as the code, it proves nothing. Frontier models have been measured editing tests and scoring code to make them pass. The cost is one extra step for a wrong test.

TREAT_SNAPSHOT_UPDATE_AS_EDIT — Treat a snapshot update as a test edit that needs a stated reason.
syrupy's `--snapshot-update` and inline-snapshot's fix mode turn a red test green by rewriting what it expects. If you run them without review, they record the regression as the new truth. The cost is reading each snapshot diff.

SKIP_TEST_FIRST_FOR_SPIKES — Skip test-first only for a spike you will delete, and rebuild the part you keep test-first.
This is a practitioner default, not a measured rule. If you keep spike code as it is, no red run ever checked it. The cost is writing the kept part twice.

PIN_BEHAVIOUR_BEFORE_REFACTOR — Pin current behaviour with tests through the public API before you change untested code.
This is a practitioner default. If you skip these tests, a refactor has no signal, and tests written afterwards describe the new code, bugs included. The cost is that pinned tests also pin current bugs, so mark values you know are wrong.

DRIVE_TESTS_THROUGH_PUBLIC_API — Drive each test through the public API with real objects or fakes, not through private helpers.
On a seeded order service, a refactor that kept behaviour broke 0 of 25 tests that used fakes. If you patch private helpers, such a refactor can break tests: it broke 9 of 25. The cost is test setup that goes through the real constructor.

DEFAULT_TO_FAKES_FOR_PORTS — Default to a hand-written in-memory fake for each port you own, such as a repository, an inventory, or a mailer.
A port is the interface your code calls to reach storage or another service. Fakes caught 18 of 20 seeded faults against 17 for mocks, and survived refactoring. If you let an agent choose, expect fewer fakes: in repos with test doubles, agents used them in 32% and other authors in 57%. The cost is a fake to maintain, plus one test that runs it and the real adapter through the same checks.

KEEP_MOCKS_FOR_PROCESS_EDGES — Keep mocks for calls whose only visible result leaves the process, such as an email sent or a payment taken.
For those calls, the call is the behaviour and no state can show it. If you use a mock anywhere else, it ties the test to the call order. The cost is a few tests that still assert calls with their arguments.

INJECT_CLOCK_AS_PARAMETER — Inject the clock and the random source into domain code as constructor parameters.
On CPython 3.14 with 505 modules loaded, a fixed clock object cost 0.06 microseconds per test, time-machine 1.82, and freezegun 1970. If domain code calls `datetime.now()`, every test is forced into global patching. The cost is one more constructor argument.

USE_TIME_MACHINE_FOR_GLOBALS — Use time-machine instead of freezegun when a clock cannot be injected.
time-machine 3.5.1 was about 1000 times faster per frozen test here than freezegun 1.5.5. If you use freezegun, it patches every loaded module, so its cost grows with imports. The cost is a tool that works only on CPython.

ADD_PROPERTY_FOR_INVARIANT — Add a Hypothesis property test for each rule that must hold for all inputs, such as totals, round trips, or all-or-nothing updates.
A property test states a rule and lets Hypothesis generate the inputs. In a published study, the average one found about 50 times as many small seeded bugs as the average unit test. If you write only examples, you can miss faults: 25 missed a 99-unit cap that one property caught in 10 of 10 seeds. The cost is writing input generators, where most users struggle.

PIN_FOUND_CASE_WITH_EXAMPLE — Pin each edge case that a property finds, or that you already know, with `@example` on the property.
A fault that needed a narrow input was found in only 4 of 10 seeds at 200 examples. If you rely on replay from the local `.hypothesis` folder, a fresh CI checkout does not have it. Only 5% of real property tests use `@example`. The cost is one decorator line per case.

RUN_NARROWEST_TARGET — Run the single new test by node id during red and green, then the covering tests.
On SQLAlchemy's 38,856 tests, one node id ran in 0.22 seconds. If you run the whole suite instead, collecting it alone took 15 seconds before any test ran. The cost is that the full suite still has to run before done.

RUN_SMALL_SETS_SERIALLY — Run a small set of tests serially, and keep pytest-xdist for the full suite.
Starting workers costs more than a short run saves. If you use pytest-xdist on a small set, it runs slower. A 29-test suite took 0.68 seconds serially, 0.81 with 4 workers, and 1.05 with 16. Following this costs nothing in the inner loop.

ADD_LFNF_TO_LAST_FAILED — Add `--lfnf=none` whenever you run `pytest --lf`.
The flag changes what `--lf` does when no failure is recorded. If you leave it out, `--lf` then runs the whole suite by default. On a large project, a quick rerun becomes a full one. Following this costs nothing.

RUN_FULL_SUITE_BEFORE_DONE — Run the full suite, in parallel when it is large, before you report the change as done.
On SQLAlchemy, 16 workers ran the full suite in 134 seconds, against 0.22 for one test. If you run only the covering tests you searched for, you can miss some: a search misses fixtures, dynamic imports, and string references. The cost is the full run once per change.

READ_SURVIVING_MUTANTS — Read the mutants that survive in the module you changed, rather than aiming for a mutation score.
A mutant is a small automatic code change a good test should catch. If you aim for a score, it can mislead: four test styles all scored 84–85% with mutmut 3.8.0. Yet on a refactor, the mock suites broke 9 of 25 tests and the fake suites broke 0. In the best suite, 15 of 18 survivors were real gaps, such as a dropped coupon. The cost is a tool needing fork, so Windows needs WSL.

USE_COVERAGE_TO_FIND_GAPS — Use branch coverage to find untested lines, not as a target to reach.
Once suite size is controlled, coverage predicts fault finding only weakly to moderately. If you set a coverage target, it rewards tests that run code without checking it. The cost is having no single number for a dashboard.

CONFIGURE_STRICT_PYTEST — Configure pytest 9 under `[tool.pytest]` with `strict = true` and `filterwarnings = ["error"]`.
Strict mode fails a mistyped marker and an unexpected `xfail` pass, and the warning filter fails a test that returns a value. If you also keep the older `[tool.pytest.ini_options]` form, it cannot sit in the same file. The cost is explicit ignores for third-party warnings.

RUN_TESTS_IN_RANDOM_ORDER — Run tests in random order with pytest-randomly.
Order dependence is one of the three most common causes of flaky tests in a study of 201 fixes. Replay a failing order with `-p randomly --randomly-seed=<seed>`. The cost is order bugs that all surface at once.

DEFAULT_TO_REAL_DB_ENGINE — Default to the production database engine for tests of queries, with each test inside a rolled-back transaction.
This is practitioner consensus, not measured here. If you use SQLite in place of Postgres, it hides dialect behaviour, and a fake hides the query itself. The cost is a container or service in the test setup.

# Output Shape

REPORT_RED_AND_GREEN_LINES — Report the red reason line and the final green summary line for each new test.
The two lines are evidence of the failure and the pass. If you only claim that a test failed first, nobody can check it. The cost is two quoted lines per test.

LIST_TEST_EDITS_SEPARATELY — List every edit to an existing test, assertion, skip, or snapshot apart from the code change, each with its reason.
A separate list with reasons shows why each test changed. If you leave it out, a reviewer cannot tell a corrected test from a weakened one. The cost is a longer report.

KEEP_TESTS_BESIDE_SRC — Keep tests in `tests/` beside a `src/` package, run with `--import-mode=importlib`.
pytest strongly suggests the src layout; mirror the package's module folders under `tests/`, and name test files with underscores only. If you add dots, pytest 9.2 `importlib` mode gives `test_a.b.py` and `test_a_b.py` one module name, and one file's tests silently replace the other's. Under the default `prepend` mode, test files need unique names. The cost is an editable install or `pythonpath = ["src"]`.

# Validation

WRITE_EXPECTATION_FROM_SPEC_CHECK — Confirm each new test's expected values come from the spec, the issue, or the user, not from running the code.
FAIL_CHECK — Verify each new test has a recorded RED run whose reason names the missing behaviour.
CHANGE_CODE_TO_GO_GREEN_CHECK — Confirm no assertion, skip, xfail, or snapshot changed in the edit that turned a test green.
LOCATE_CHECK — Confirm the covering tests ran before the first edit and after the last one.
DRIVE_TESTS_THROUGH_PUBLIC_API_CHECK — Run `python references/check_test_doubles.py <test dir>` and confirm no PRIVATE_PATCH line comes from this change.
RUN_FULL_SUITE_BEFORE_DONE_CHECK — Confirm the full suite passed after the last edit.
PIN_FOUND_CASE_WITH_EXAMPLE_CHECK — Confirm every property failure found during the change is pinned with `@example`.
CONFIGURE_STRICT_PYTEST_CHECK — Verify `[tool.pytest]` sets `strict = true` and `filterwarnings = ["error"]`, or the report says why not.
