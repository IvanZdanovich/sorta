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
Done when every layer under `DEFAULT_TO_ONE_TOOL_EACH` has one tool or a named gap. If you configure before mapping, duplicate tools and missing layers both survive.

CONFIGURE — Configure one change at a time: pin, upgrade, `extend-select`, families, type checker, then architecture and project checks.
Done when each step is its own commit with its fixes. If you mix them into one change, a ruff upgrade across 0.16 and new families turn CI red with no single cause to revert.

PROVE — Prove each tool fails on a planted violation and reports a non-zero file count over its paths, then revert the plant.
Done when every gate step has been seen exiting non-zero and naming its file count. If you wire a gate before proving it, a scanner that sees zero files or exits 0 on findings stays green forever.

WIRE — Wire each proven check into the slot its speed fits: editor, pre-commit, agent hook, CI, or schedule.
Done when CI runs the order in `ORDER_CI_BY_SPEED`, the audit also runs weekly, and every tool runs every subcommand it needs.

VALIDATE — Validate the setup by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# Reasoning Principles

DEFAULT_TO_ONE_TOOL_EACH — Default to exactly one tool per layer: format, lint, types, security, architecture, hygiene, and dependency advisories.
One tool per layer keeps one config and one set of suppressions. If you put two tools on one layer, both double and must stay in step. If you leave a layer empty, nothing sees that defect class. The cost is one tool's blind spots, which the project checks below then cover.

EXTEND_RUFF_DEFAULTS — Extend ruff's defaults with `extend-select` rather than replacing them with `select`.
The default set grew from 59 to 413 rules in ruff 0.16.0. Since 0.17.0 it holds 407, including most `B`, `ASYNC`, `S`, and `PERF` rules. If you keep a `select = [...]` list written before 0.16.0, it silently turns most of these off. The cost is that each ruff upgrade can bring new default rules.

SELECT_RUFF_SERVICE_FAMILIES — Select ruff's `ASYNC`, `FAST`, `S`, `B`, `UP`, `RUF`, and `PERF` families on every web service.
On a seeded FastAPI app with 35 defects, these families caught 17 with zero false alarms. If you keep ruff 0.17.1 defaults, they catch only 6, and `ASYNC240` (blocking `Path` reads) is not in them. The cost is one round of fixes, and `S101` ignored for `tests/**` only.

CURATE_FAMILIES_OVER_ALL — Curate rule families one at a time instead of selecting `ALL`.
Curated families keep noise low. If you select `ALL` with preview, the seeded app got 55 false alarms for the same 17 hits, and a 200,000-line service got 31,243 findings. An upgrade can also turn CI red with no code change. The cost is useful rules that stay off until someone adds them.

PIN_ANALYSER_VERSIONS — Pin every analyser to an exact version, and upgrade each one in a change of its own.
Analyser releases change rule sets and type inference. If you use a floating `ruff>=0.5`, a dependency refresh becomes a CI outage with no visible cause. The cost is upgrade work that someone must schedule.

CONVERT_DEPENDS_WITH_FAST002 — Convert `x: T = Depends(f)` to `Annotated[T, Depends(f)]` with `ruff check --select FAST002 --fix` instead of ignoring `B008`.
Both rules flag the default form. If you ignore `B008`, the pattern stays legal, so it spreads. The cost is a one-time diff across every endpoint.

REMOVE_DUPLICATE_LINTERS — Remove bandit and flake8-async once ruff's `S` and `ASYNC` families are on.
Ruff `S` caught the same 8 seeded security defects as bandit 1.9.4, faster and in one config. If you keep both, you get noise. On the large service, 82% of bandit's 346 findings were `assert` statements. flake8-async added 24 false alarms from `ASYNC910` and no blocking-call hit. The cost is losing bandit's few checks ruff has not ported.

ADD_PROJECT_BLOCKING_CHECK — Add a project AST check for sync database sessions and blocking helpers called inside `async def`.
The 168-line `references/check_async_blocking.py` caught both with zero false alarms in milliseconds. If you rely on general tools, none catches a sync SQLAlchemy `Session` in `async def` or a blocking same-module helper called from one. The cost is a small script to own, and it stays module-local.

KEEP_RUNTIME_LOOP_SIGNAL — Keep a runtime event-loop lag metric, because a clean `ASYNC` run does not prove nothing blocks.
Static checks cannot see blocking inside C extensions and other modules. If you trust a clean run, you miss cases: ruff `ASYNC212` misses the chained `httpx.Client().get(url)` form, which every tool in the study missed. The cost is metrics plumbing in each service.

PICK_ONE_GATE_TYPE_CHECKER — Pick one type checker as the CI gate and write down which one and why.
Keep mypy on a large mypy-clean codebase, adding `--num-workers` in CI. Use pyright in `standard` mode for new code or code under 50,000 lines: it caught all 7 type-visible seeded defects with zero false alarms. Exclude zuban where AGPL-3.0 is a problem. The cost is the other checkers' strengths, which stay unused.

JUDGE_CHECKERS_BY_CONFORMANCE — Judge type checkers by the official `python/typing` conformance results rather than blog rankings.
In 2026 results, mypy was fully conformant on 82 of 146 tests, pyright 131, ty 133, pyrefly 139, and zuban 146. Blogs ranking ty last used early-2026 data. Pyrefly is stable since 1.0 in May 2026, and ty is still a 0.0.x beta. The cost is a lookup, since these numbers move each release.

MAKE_DEPRECATIONS_ERRORS — Make the gate type checker report deprecated APIs as errors.
Code models emit deprecated APIs systematically. If you keep checker defaults, most hide them. By default, mypy has the check off. Pyright shows only a hint, and pyrefly's text output hides warnings. zuban with the code on caught `.dict()` but missed `@app.on_event`. The cost is third-party deprecations surfacing too.

```text
pyright, basedpyright   reportDeprecated = "error"
mypy                    enable_error_code = ["deprecated"]
ty                      [tool.ty.rules] deprecated = "error"
pyrefly                 --error deprecated
```

SET_PYDANTIC_CONSTRUCTOR_POLICY — Set Pydantic constructor typing to strict on purpose, as `init_typed = true` under `[tool.pydantic-mypy]`, and record the choice.
`Order(id="seven")` with `id: int` is reported by pyright and zuban, but not by mypy's plugin default or pyrefly's lax mode. If you switch checkers without a recorded choice, this policy flips silently. The cost is some valid string coercions flagged in tests.

MIGRATE_CHECKER_BY_PACKAGE — Migrate to a new type checker package by package, behind a baseline, with the old one still gating.
On a mypy-clean 200,000-line service, pyright reported 503 errors, ty 806, and zuban 509. These are disagreements over SQLAlchemy and Pydantic patterns, not bugs. Pyrefly reads `[tool.mypy]` and showed only 9, so it is the cheapest move off mypy. The cost is two checkers running for a while.

RUN_FAST_CHECKER_AFTER_EDITS — Run pyrefly or ty as an advisory check after every agent or editor edit, and keep the gate checker in CI.
On 200,000 lines, ty took 0.37 seconds and pyrefly 0.66, against 25 for cold mypy and 13 for pyright. If you count on warm mypy at 0.68 seconds, fresh agent sandboxes and CI runners start cold. The cost is two checkers that disagree, so promote the fast one only after triage.

INSTALL_SEMGREP_AS_TOOL — Install semgrep as a standalone tool with `uvx semgrep==<version>`, never as a project dependency.
A standalone tool resolves apart from the project's dependencies. If you add semgrep 1.181 to the project, it pins `opentelemetry-api<1.38`, and FastAPI 0.143.2 needs 1.44 or later, so the resolver refuses. The cost is one tool versioned outside the lockfile.

PASS_SEMGREP_ERROR_AND_TARGETS — Pass semgrep `--error` and explicit target paths on every run.
Inside a git repo, semgrep scans only tracked files. If you leave out `--error`, it exits 0 on findings. If you target an ignored path, it prints "Scanning 0 files" and exits 0 as a success. Both look like a clean scan. The cost is listing targets in the CI step.

WRITE_ROUTE_TAINT_RULE — Write a semgrep taint rule from route parameters to outbound URLs and file paths, starting from `references/semgrep-rules.yaml`.
Taint tracking follows untrusted input to a dangerous call. The shipped rule caught SSRF and path traversal that no other tool reported. If you rely on the public registry, it has one FastAPI rule, wildcard CORS, and FastAPI modelling is a paid Pro feature. The cost is that the free engine stops at the function boundary.

DEFAULT_TO_CROSS_MODULE_TAINT — Default to CodeQL or semgrep Pro when request data crosses modules before a sink in a service handling money, credentials, or tenant data.
CodeQL models FastAPI request parameters, but this study did not measure its recall. If you rely on the free semgrep engine, it sees taint only inside one function. A value passed to a helper module reaches the sink unseen. The cost is a slower scan, or a paid licence.

FORBID_FRAMEWORK_IN_DOMAIN — Forbid `fastapi` and `starlette` imports from the domain package with an import-linter `forbidden` contract.
The contract keeps business logic testable alone, and it errors unless `include_external_packages = true` is set, so set it. If you rely on a README comment, it does not stop the import. The cost is explicit `ignore_imports` entries for real exceptions.

FORBID_DOMAIN_CYCLES — Forbid import cycles among domain modules with an import-linter `acyclic_siblings` contract.
A cycle stops a module being tested or extracted alone. If you declare Tach with one module per package, it can hide a cycle. It hid the seeded cycle completely, and found it only once modules were declared per file. The cost is moving shared code down into a lower module.

RUN_EVERY_TACH_COMMAND — Run `tach check-external` as well as `tach check` wherever tach is used.
`cannot_depend_on_external` bans are reported only by `check-external`. If you run `tach check` alone, it passes while the ban is broken. Following it costs nothing.

RUN_DEPTRY_IN_CI — Run deptry in CI to fail on dependencies declared but unused, or imported but only declared through another package.
Both deptry and tach flagged `pydantic` imported while only `fastapi` was declared. If you leave that undeclared, the import breaks when FastAPI drops it. If you keep unused declarations, they widen the attack surface. The cost is config for optional extras.

IGNORE_REGISTRATION_DECORATORS — Ignore route-registering decorators in vulture with `--ignore-decorators "@router.*" "@app.*"`, or keep it out of the gate.
Routes are registered by decorator. If you run vulture without the flag, it reports every route as unused: 31 false alarms for 1 real dead function. The cost is that truly unused routes stay invisible to it.

AUDIT_LOCKFILE_ON_SCHEDULE — Audit the lockfile on every dependency change and on a weekly schedule.
New advisories arrive without code changes, so a weekly run catches them. On one lockfile, `uv audit --frozen` found 26 advisories in 1.35 seconds. pip-audit found 12 in 26 seconds, because the two use different advisory databases. The cost is that `uv audit` is still a preview whose flags may change.

WRITE_AST_CHECK_FOR_CONVENTION — Write a small Python `ast` check when a convention reads "never X inside Y" and review has caught it twice.
One production service enforces four domain rules in 713 lines that run in 1.6 seconds. If you reach for other tools, you hit limits. Ruff has no plugin system, and a pylint plugin was the slowest linter studied. semgrep cannot tell a decorated `async def` from a decorated `def`. The cost is a small analyser to own and test.

NAME_ENFORCING_COMMAND — Name the command that enforces each project convention in the same paragraph as the convention, as in "Enforced by `uv run task lint_org_scope`".
An agent or a new engineer can then run the check that defines done. If you leave the check only in CI files, the convention gets broken and fixed one review at a time. The cost is docs that must change with the checks.

GIVE_SUPPRESSIONS_CODE_REASON — Give every suppression a rule code and a reason, and fail on unused ones.
Turn on ruff `RUF100`, mypy `warn_unused_ignores`, or pyright `reportUnnecessaryTypeIgnoreComment`. If you write a bare `# noqa` or `# type: ignore`, it also hides every later finding on that line. The cost is longer comments.

DEFAULT_TO_NARROW_RULE_LANDING — Default to landing a new rule on one directory and widening it once that directory is clean.
For existing violations, `ruff check --add-noqa` records them once and they shrink as code is touched. If you land a rule red across the repo, it tends to get disabled instead of fixed. The cost is uneven coverage for a while.

DEFAULT_TO_FAST_PRECOMMIT — Default to keeping pre-commit under one second, with only `ruff format` and `ruff check`.
Type checks run in the editor, the agent hook, and CI instead. If you make hooks slow, people skip them with `--no-verify`, which disables the fast checks too. The cost is type errors found a little later.

GIVE_AGENTS_QUIET_FEEDBACK — Give coding agents an after-edit check that is fast, quiet, and fails on the classes they get wrong.
Feeding analyser findings back to a model cut security issues from over 40% to 13% in one study. If you give the agent noisy output, such as `ALL`, it learns to fix style or to ignore output. The cost is curating rules before handing them to the agent.

# Output Shape

START_FROM_BASELINE — Start a new service from the `pyproject.toml` baseline in `references/baseline.md`, adjusting the package names.
It holds the pins, ruff families, pyright settings, and the three import contracts measured in this skill. If you type a config from memory, you drop one of the settings that fail silently. The cost is a baseline that needs its pins refreshed.

ORDER_CI_BY_SPEED — Order CI steps from fastest to slowest, each failing the job: format, lint, project checks, types, architecture, hygiene, semgrep, audit.
Ruff takes about 0.1 seconds and the audit over a second, so a cheap failure is reported before an expensive step runs. If you let a step only warn, nobody reads it. The cost is a longer CI file with one step per tool.

COPY_CHECKS_INTO_PROJECT — Copy each shipped check from `references/` into the project's own scripts directory, and run it from there by path.
A check run from the project tree is versioned with the code it guards. If you run it from the skill folder, that folder may be absent on CI runners and in other clones. The cost is a copy to update when the shipped check improves.

# Validation

EXTEND_RUFF_DEFAULTS_CHECK — Confirm `[tool.ruff.lint]` uses `extend-select` and carries no `select` key.
SELECT_RUFF_SERVICE_FAMILIES_CHECK — Verify the ruff config selects `ASYNC`, `FAST`, `S`, `B`, `UP`, `RUF`, and `PERF`, and ignores `S101` only under tests.
CURATE_FAMILIES_OVER_ALL_CHECK — Confirm no ruff config selects `ALL`.
PIN_ANALYSER_VERSIONS_CHECK — Verify every analyser is pinned to an exact version in the lockfile or in its `uvx` command.
REMOVE_DUPLICATE_LINTERS_CHECK — Confirm neither bandit nor flake8-async runs where ruff `S` and `ASYNC` are selected.
ADD_PROJECT_BLOCKING_CHECK_CHECK — Run the async blocking check over the source tree on an async service, and confirm it exits 0.
PICK_ONE_GATE_TYPE_CHECKER_CHECK — Confirm exactly one type checker fails CI, and the project docs name it and the reason.
MAKE_DEPRECATIONS_ERRORS_CHECK — Run the gate type checker on a planted `.dict()` call on a Pydantic model, and confirm it exits non-zero.
SET_PYDANTIC_CONSTRUCTOR_POLICY_CHECK — Confirm the Pydantic constructor policy is set in config and written down.
PASS_SEMGREP_ERROR_AND_TARGETS_CHECK — Verify every semgrep command passes `--error` and explicit target paths.
FORBID_FRAMEWORK_IN_DOMAIN_CHECK — Run `lint-imports` with a planted `import fastapi` in the domain package, and confirm it fails.
RUN_EVERY_TACH_COMMAND_CHECK — Confirm CI runs `tach check-external` wherever it runs `tach check`.
AUDIT_LOCKFILE_ON_SCHEDULE_CHECK — Verify the audit runs on lockfile changes and on a weekly schedule.
GIVE_SUPPRESSIONS_CODE_REASON_CHECK — Run a search for `# noqa` and `# type: ignore` without a code, and confirm it finds none.
PROVE_CHECK — Confirm every gate step was seen failing on a planted violation and printing a non-zero file count.
DEFAULT_TO_FAST_PRECOMMIT_CHECK — Run the pre-commit hooks on a typical change, and confirm they finish in under one second.
BUILD_CHECK — Run every configured analyser over the project, and confirm each exits 0 on the clean tree.
