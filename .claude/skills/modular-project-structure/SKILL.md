---
name: modular-project-structure
description: Use when creating a module, deciding where code, tests, or docs go, naming files, or reviewing a project layout, keeping one concept per module folder with its README, public surface, and tests beside the code. Not for code-level design choices; use simple-code-design.
---

# Intent

Produce a project where each folder is one concept that a person or an agent can find, read, and change on its own. When entries conflict or none applies, choose the layout where a new reader finds the code from the feature name alone.

# Reasoning Principles

MODULES_BY_CONCEPT_NOT_LAYER — Split by feature, such as `search/` or `billing/`; shared plumbing gets a module once two features use it.
Wrong: split by layer, such as `models/`, `services/` and `views/`. One feature is scattered over every folder, so each change touches them all.
Check: a feature's change touches one module, or names in its intent why it spans more.
Why: keep the layout a project already has unless a change shows this problem.

MODULE_README_ONLY_FOR_WHAT_CODE_CANNOT_SHOW — Write a `README.md` for a purpose, a limit, or a decision, and link to code rather than copying it.
Wrong: write one that repeats the code. It goes stale at the next change.
Check: each README in a touched module still matches its code and says something the code does not.

ONE_ENTRY_FILE_PER_MODULE_IMPORTS_ONLY_THROUGH_IT — The entry file is `__init__.py` or `index.ts`; it is only a convention until an import linter enforces it.
Wrong: reach into another module's files. You couple to its internals, so a refactor inside one module breaks another.
Check: no import reaches past another module's entry file.
Cost: a list of exports to maintain; an entry file with side effects can enlarge a frontend bundle.

TESTS_BESIDE_CODE_IN_MODULE_FOLDER — Name them `test_<topic>.py` or `<topic>.test.ts`; tests that need a running system can live in one top-level folder.
Wrong: mirror the source in `tests/` without a language guide that asks for it. You sync it by hand, and a moved module leaves its tests behind.
Check: each module's tests sit in its folder, or in a mirrored tree the language's guide sets.
Why: where the language's test guide sets a separate tree, such as Python's `tests/` beside `src/`, mirror the module folders there.

INTENT_AND_REVIEW_FILES_IN_MODULE_CROSS_MODULE_IN_DOCS — Keep `<topic>.intent.md` and `<topic>.review.md` in the module's folder, and work across modules in `docs/`.
Wrong: collect all work files in one folder. A reader of the code does not see that work on it is open.
Check: a glob for `*.intent.md` finds each open work file beside its code.

FILE_NAMED_BY_ONE_CONTENT_KIND_SUFFIX_LAST — A suffix such as `.test.ts` lets tools find files by kind: `login-screen.ui.spec.ts`, `test_login_integration.py`, `login_integration_test.go`.
Wrong: name a file `utils.py` or `helpers.ts`. It attracts unrelated code.
Check: each new file holds the one thing its name says.
Why: `.intent.md` and `_test.py` work the same way. Vitest, Jest and Playwright skip `login.test.integration.ts`, pytest fails on a dotted module name, and Go reads `_js` or `_linux` as a build target.

FILE_NAME_UNIQUE_IN_PROJECT_REPEATS_FOLDER_SUBJECT — Write `search_commands.py`, not `commands/search.py`; keep names a framework fixes, such as `index.ts` or `models.py`.
Wrong: name two files `test_query.py`, or one `commands/search.py`. Tabs and file search show the name alone.
Check: Run `git ls-files | sed 's|.*/||' | sort | uniq -d`, and confirm it lists only names a tool or framework fixes, and copies kept on purpose.
Why: two `test_query.py` files in folders without `__init__.py` stopped pytest 9.1 with "import file mismatch". Python cannot import `search.commands.py`, so use `_`.

GIT_LS_FILES_AND_GREP_ARE_THE_PROJECT_MAP — Search by file and symbol name before you open files; `-w` matches whole words, but `\b` fails on macOS.
Wrong: write a map of files into `CLAUDE.md` or `AGENTS.md`. It goes stale at the next move.
Check: no instruction file lists the project's files, and that `used(name)` was run for each renamed or changed public name.
Why: in a 2026 study, such files raised agent cost by over 20% and not success. A vague name finds too much with `git grep`: `run` gave 275 lines in one project, `unit_trust` four.

```text
file(subject, kind)   git ls-files "*<subject>*<kind>.*"
defined(name)         git grep -nwE "(def|class|function|const|type|interface) <name>"
used(name)            git grep -nw "<name>"
tests(name)           git grep -lw "<name>" -- "*test*"
```

GENERATED_CODE_UNDER_GENERATED_FOLDER_OR_GEN_SUFFIX — One glob, such as `generated/` or `.gen.ts`, then excludes it from lint, coverage, and review.
Wrong: put it beside hand-written files with no marker. Someone may edit a file the next run overwrites. In a study, a generated API client and a generated auth schema sat that way, so every tool needed its own exclude.
Check: one glob selects every generated file and no hand-written one.

SUB_MODULES_ONLY_WHEN_FOLDER_EXCEEDS_ONE_SCREEN — A folder that fits on one screen can still be read at a glance.
Wrong: nest in advance. You add paths to learn and imports to keep, for code that may never come.
Check: each sub-module's parent folder no longer fitted on one screen.

CI_FAILS_WHEN_TEST_FILE_NOT_COLLECTED — Compare files with `vitest list`, `pytest --collect-only -q`, `go test -list .`, or `cargo test -- --list`.
Wrong: trust a green run. A misnamed test file is skipped with no warning.
Check: Run the CI's collection check after adding a misnamed test file, and confirm it fails.
Why: of 23 seeded files, Vitest, Jest, Playwright, pytest, `go test` and Cargo skipped 9, such as `login.e2e.ts`, `tests_login.py` and `tests/integration/login.rs`. Two fresh agents set up CI without this check.

# Output Shape

MODULE_FOLDER_README_ENTRY_CODE_TESTS_WORK_FILES — Name code and tests by topic, as below; the README is there only when needed.
Wrong: add empty `utils/` and `types/` folders to every module. A reader opens them to find nothing.
Check: each new module folder follows the shape.

```text
src/<pkg>/search/
  README.md              purpose, public surface, decisions
  __init__.py            the public surface
  search_query.py
  test_search_query.py
  tag-filter.intent.md   open work
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
