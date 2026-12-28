---
name: python-static-analysis-setup
description: Use when setting up, changing, or reviewing Python static analysis - ruff rules, choosing a type checker, semgrep, bandit, import-linter, tach, deptry, vulture, dependency audits, custom AST checks, suppressions, and the gates that run them. Not for JavaScript; use javascript-static-analysis-setup.
---

# Intent

Produce a Python static-analysis setup that runs on every change, sees every file it claims, fails on the defect classes that matter, and stays quiet otherwise.
When entries conflict or none applies, choose the reading backed by a run on real code over a documented claim, and one tool per layer over overlap.

# Steps

FLOW: READ → MAP → CONFIGURE → PROVE → WIRE → VALIDATE

READ — Read the installed analyser versions, `pyproject.toml`, the CI workflow, and the pre-commit config before changing anything.
Done when each tool's exact version is known and each version-dependent entry is read against it. If you skip this, advice follows memory of older releases, such as ruff's 59-rule defaults.

MAP — Map each analysis layer to the one tool that covers it, and list the layers no tool covers.
Done when every layer under `ONE_TOOL_PER_LAYER_FORMAT_TO_ADVISORIES` has one tool or a named gap. If you configure before mapping, duplicate tools and missing layers both survive.

CONFIGURE — Configure one change at a time: pin, upgrade, `extend-select`, families, type checker, then architecture and project checks.
Done when each step is its own commit with its fixes. If you mix them into one change, a ruff upgrade across 0.16 and new families turn CI red with no single cause to revert.

PROVE — Prove each tool fails on a planted violation and reports a non-zero file count over its paths, then revert the plant.
Done when every gate step has been seen exiting non-zero and naming its file count. If you wire a gate before proving it, a scanner that sees zero files or exits 0 on findings stays green forever.

WIRE — Wire each proven check into the slot its speed fits: editor, pre-commit, agent hook, CI, or schedule.
Done when CI runs the order in `CI_FASTEST_FIRST_EACH_STEP_FAILS`, the audit also runs weekly, and every tool runs every subcommand it needs.

VALIDATE — Validate the setup by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# References

| Situation                                                             | File                                                                 |
| --------------------------------------------------------------------- | -------------------------------------------------------------------- |
| Starting a new service's `pyproject.toml`                             | `references/new-service-pyproject-ruff-and-type-checker-config.md`   |
| Choosing ruff rules, or replacing bandit or flake8-async              | `references/ruff-rule-families-replacing-bandit-and-flake8-async.md` |
| Choosing, configuring, or changing the type checker                   | `references/mypy-pyright-pyrefly-and-ty-choice.md`                   |
| Adding security rules that follow request data                        | `references/semgrep-taint-rules-and-codeql-choice.md`                |
| Adopting or suppressing a rule, ordering CI, or giving agents a check | `references/lint-rule-adoption-pre-commit-and-ci-order.md`           |
| Guarding module boundaries, or finding unused code and packages       | `references/import-linter-tach-deptry-and-vulture.md`                |

# Reasoning Principles

ONE_TOOL_PER_LAYER_FORMAT_TO_ADVISORIES — The layers are format, lint, types, security, architecture, hygiene, and dependency advisories.
Wrong: put two tools on one layer. Both double and must stay in step. If you leave a layer empty, nothing sees that defect class.
Check: no layer has two tools, and an empty one is named.

RUFF_EXTEND_SELECT_NOT_SELECT — The defaults grew from 59 to 413 rules in ruff 0.16.0, and hold 407 since 0.17.0.
Wrong: keep a `select = [...]` list written before 0.16.0. It silently turns most of the new rules off.
Check: `[tool.ruff.lint]` uses `extend-select` and carries no `select` key.
Why: Since 0.17.0 it holds 407, including most `B`, `ASYNC`, `S`, and `PERF` rules.

RUFF_ASYNC_FAST_S_B_UP_RUF_PERF_ON_WEB_SERVICE — Ignore `S101` for `tests/**` only.
Wrong: keep the defaults. Blocking `Path` reads, rule `ASYNC240`, pass.
Check: the ruff config selects `ASYNC`, `FAST`, `S`, `B`, `UP`, `RUF`, and `PERF`, and ignores `S101` only under tests.
Why: on a seeded FastAPI app with 35 defects, these families caught 17 with zero false alarms, and ruff 0.17.1 defaults 6.

ANALYSER_PINNED_EXACT_UPGRADED_IN_OWN_CHANGE — Releases change rule sets and type inference.
Wrong: use a floating `ruff>=0.5`. A dependency refresh becomes a CI outage with no visible cause.
Check: every analyser is pinned to an exact version in the lockfile or in its `uvx` command.

AST_CHECK_FOR_SYNC_SESSION_OR_HELPER_IN_ASYNC_DEF — Start from `references/check_async_blocking.py`; it sees one module at a time.
Wrong: rely on general tools. None catches a sync SQLAlchemy `Session` in `async def`, or a blocking helper called from one.
Check: Run the async blocking check over the source tree on an async service, and confirm it exits 0.
Why: The 168-line `references/check_async_blocking.py` caught both with zero false alarms in milliseconds.

EVENT_LOOP_LAG_METRIC_BESIDE_ASYNC_RULES — Static checks cannot see blocking inside C extensions and other modules.
Wrong: trust a clean run. You miss cases.
Check: the service exports the metric.
Why: ruff `ASYNC212` and every other tool in the study missed the chained `httpx.Client().get(url)` form.

ONE_GATE_CHECKER_MYPY_IF_CLEAN_ELSE_PYRIGHT — Write down which one and why; keep mypy on a large mypy-clean codebase, with `--num-workers` in CI.
Wrong: let two checkers fail CI. They disagree, and people add ignores for both.
Check: exactly one type checker fails CI, and the project docs name it and the reason.
Why: pyright in `standard` mode suits new code or code under 50,000 lines: it caught all 7 type-visible seeded defects with zero false alarms. zuban is AGPL-3.0.

SEMGREP_ERROR_FLAG_AND_EXPLICIT_TARGETS — Pass `--error` and the paths on every run; inside a git repo it scans only tracked files.
Wrong: leave them out. It exits 0 on findings, or prints "Scanning 0 files" for an ignored path. Both look clean.
Check: every semgrep command passes `--error` and explicit target paths.

LOCKFILE_AUDIT_ON_CHANGE_AND_WEEKLY — New advisories arrive without code changes.
Wrong: audit only when the lockfile changes. A new advisory for an old version stays unseen.
Check: the audit runs on lockfile changes and on a weekly schedule.
Why: on one lockfile, `uv audit --frozen` found 26 advisories in 1.35 seconds, and pip-audit 12 in 26 seconds. `uv audit` is still a preview whose flags may change.

SUPPRESSION_HAS_CODE_AND_REASON_UNUSED_FAILS — Turn on ruff `RUF100`, mypy `warn_unused_ignores`, or pyright `reportUnnecessaryTypeIgnoreComment`.
Wrong: write a bare `# noqa` or `# type: ignore`. It also hides every later finding on that line.
Check: Run a search for `# noqa` and `# type: ignore` without a code, and confirm it finds none.

# Output Shape

NEW_SERVICE_COPIES_PINNED_STARTER_CONFIGS — Copy the `pyproject.toml` in `references/new-service-pyproject-ruff-and-type-checker-config.md`, adjust the package names, and refresh its pins.
Wrong: type a config from memory. You drop one of the settings that fail silently.
Check: the config holds every setting of the baseline.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
PROVE_CHECK — Confirm every gate step was seen failing on a planted violation and printing a non-zero file count.
BUILD_CHECK — Run every configured analyser over the project, and confirm each exits 0 on the clean tree.
