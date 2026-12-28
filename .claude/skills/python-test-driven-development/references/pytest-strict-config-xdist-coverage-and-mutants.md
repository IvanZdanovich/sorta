# pytest strict config, xdist, coverage, and mutants

SMALL_TEST_SET_SERIAL_XDIST_ONLY_FOR_FULL_SUITE — Starting workers costs more than a short run saves.
Wrong: use pytest-xdist on a small set. It runs slower.
Check: the inner loop passes no `-n`.
Why: a 29-test suite took 0.68 seconds serially, 0.81 with 4 workers, and 1.05 with 16.

PYTEST_LF_ALWAYS_WITH_LFNF_NONE — Run `pytest --lf --lfnf=none`; the second flag decides what happens when no failure is recorded.
Wrong: leave it out. `--lf` then runs the whole suite by default. On a large project, a quick rerun becomes a full one.
Check: no command has `--lf` alone.

SURVIVING_MUTANTS_READ_IN_CHANGED_MODULE_NOT_SCORE — A mutant is a small automatic code change a good test should catch; the tool needs fork.
Wrong: aim for a mutation score. It hides which gaps are real.
Check: each survivor in the changed module was judged.
Why: four test styles all scored 84–85% with mutmut 3.8.0, yet a refactor broke 9 of 25 mock tests and no fake tests. In the best suite, 15 of 18 survivors were real gaps. Windows needs WSL.

BRANCH_COVERAGE_FINDS_GAPS_NOT_A_TARGET — Once suite size is controlled, it predicts fault finding only weakly to moderately.
Wrong: set a coverage target. It rewards tests that run code without checking it.
Check: the uncovered lines were read.

PYTEST_9_STRICT_TRUE_AND_FILTERWARNINGS_ERROR — Set `strict = true` and `filterwarnings = ["error"]` under `[tool.pytest]`.
Wrong: keep the older `[tool.pytest.ini_options]` beside it. The two cannot sit in the same file.
Check: `[tool.pytest]` sets `strict = true` and `filterwarnings = ["error"]`, or the report says why not.
Why: strict mode fails a mistyped marker and an unexpected `xfail` pass, and the filter fails a test that returns a value.

PYTEST_RANDOMLY_FOR_TEST_ORDER — Replay a failing order with `-p randomly --randomly-seed=<seed>`.
Wrong: keep one fixed order. Tests that depend on each other pass until a new test moves them.
Check: the suite passes in several random orders.
Why: order dependence is one of the three most common causes of flaky tests in a study of 201 fixes.

TESTS_BESIDE_SRC_WITH_IMPORTMODE_IMPORTLIB_NO_DOTS — Mirror the package's folders under `tests/`, and run with `--import-mode=importlib`.
Wrong: name a file `test_a.b.py` beside `test_a_b.py`. Both get one module name, and one file's tests silently replace the other's.
Check: no test file name holds a dot before `.py`.
Why: this is pytest 9.2 `importlib` behaviour. Under the default `prepend` mode, test files need unique names. The `src/` layout needs an editable install or `pythonpath = ["src"]`.
