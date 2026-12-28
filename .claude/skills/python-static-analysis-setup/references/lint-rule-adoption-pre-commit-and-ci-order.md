# Lint rule adoption, pre-commit, and CI order

CONVENTION_NAMES_ITS_COMMAND_IN_SAME_PARAGRAPH — Write "Enforced by `uv run task lint_org_scope`".
Wrong: leave the check only in CI files. The convention gets broken and fixed one review at a time.
Check: each convention in the docs names its command.

RULE_LANDS_ON_ONE_DIRECTORY_THEN_WIDENS — Record existing violations once with `ruff check --add-noqa`.
Wrong: land a rule red across the repo. It tends to get disabled instead of fixed.
Check: the next directory is added only when the first is clean.

PRE_COMMIT_UNDER_1S_ONLY_RUFF — Run `ruff format` and `ruff check`; types belong in the editor, the agent hook, and CI.
Wrong: make hooks slow. People skip them with `--no-verify`, which disables the fast checks too.
Check: Run the pre-commit hooks on a typical change, and confirm they finish in under one second.

AGENT_AFTER_EDIT_CHECK_FAST_QUIET_ON_ITS_MISTAKES — Fail only on the classes that agents get wrong.
Wrong: give the agent noisy output, such as `ALL`. It learns to fix style or to ignore output.
Check: the hook prints nothing on clean code.
Why: feeding analyser findings back to a model cut security issues from over 40% to 13% in one study.

CI_FASTEST_FIRST_EACH_STEP_FAILS — Order: format, lint, project checks, types, architecture, hygiene, semgrep, audit.
Wrong: let a step only warn. Nobody reads it.
Check: no step only warns.
Why: Ruff takes about 0.1 seconds and the audit over a second, so a cheap failure is reported before an expensive step runs.

SHIPPED_CHECKS_COPIED_INTO_PROJECT_SCRIPTS — Copy them from `references/`, and run them there by path.
Wrong: run it from the skill folder. That folder may be absent on CI runners and in other clones.
Check: CI calls no file in the skill folder.
