---
name: modular-project-structure
description: Use when creating a module, deciding where code, tests, or docs go, naming files, or reviewing a project layout, keeping one concept per module folder with its README, public surface, and tests beside the code. Not for code-level design choices; use simple-code-design.
---

# Intent

Produce a project where each folder is one concept that a person or an agent can find, read, and change on its own. When entries conflict or none applies, choose the layout where a new reader finds the code from the feature name alone.

# Reasoning Principles

SPLIT_BY_CONCEPT — Split the code into modules by the concept or feature they serve, such as `search/` or `billing/`, not by technical layer.
A concept module keeps one feature together, and shared plumbing gets its own module only once two features use it. If you split by layer, such as `models/`, `services/` and `views/`, one feature is scattered over every folder, so each change touches them all. Keep the layout a project already has unless a change shows this problem. The cost is a judgment about where each concept ends.

GIVE_EACH_MODULE_A_README — Give a module a `README.md` when it has a purpose, a limit, or a decision that its code cannot show.
It is the first file a reader or an agent opens. Keep it to what the code cannot say, and link to code rather than copying it. If you write one that repeats the code, it goes stale at the next change. The cost is one more file to update.

EXPOSE_ONE_PUBLIC_SURFACE — Expose each module through one entry file, such as `__init__.py` or `index.ts`, and import other modules only through theirs.
One entry file keeps a module's internals private. If you reach into another module's files, you couple to its internals, so a refactor inside one module breaks another. The entry file is only a convention until an import linter enforces it. The cost is a list of exports to maintain, and an entry file with side effects can enlarge a frontend bundle.

KEEP_TESTS_BESIDE_CODE — Keep tests in the module folder, named by the convention of the language, such as `test_<topic>.py` or `<topic>.test.ts`.
Tests that need a running system can live in one top-level folder. Where the language's test guide sets a separate tree, such as Python's `tests/` beside `src/`, mirror the module folders there. If you otherwise mirror the source in `tests/`, you must sync it by hand, and a moved module leaves its tests behind.

KEEP_WORK_FILES_IN_MODULE — Keep a module's `<topic>.intent.md` and `<topic>.review.md` in its folder, and work across modules in `docs/`.
Then open work is found where the code is, and a glob lists it across the project.

NAME_FILES_BY_CONTENT — Name each file after the one thing it holds, in the case convention of the language, with a suffix that says its kind.
A suffix such as `.intent.md`, `.test.ts` or `_test.py` lets tools find files by kind. Put the kind last before the extension: `login-screen.ui.spec.ts`, `test_login_integration.py`, `login_integration_test.go`. If you name a file `utils.py` or `helpers.ts`, it attracts unrelated code. Vitest, Jest and Playwright skip `login.test.integration.ts`, pytest fails on a dotted module name, and Go reads `_js` or `_linux` as a build target.

MAKE_FILE_NAMES_SPECIFIC — Make each file name say its subject and kind without its folder, and use it once in the project.
Editor tabs and file search often show the name alone. If you write `commands/search.py`, it looks like any other search module, and `search_commands.py` does not. Two `test_query.py` files in folders without `__init__.py` stopped pytest 9.1 with "import file mismatch". Python needs `_`, because it cannot import `search.commands.py`. Keep names a tool or framework fixes, such as `index.ts` or `models.py`. The cost is a longer name that repeats the folder.

SEARCH_NAMES_BEFORE_OPENING — Search by file and symbol name before you open files, and let these commands be the project's map.
They read the real files, so they are never out of date. If you write a map into `CLAUDE.md` or `AGENTS.md`, it goes stale at the next move: in a 2026 study, such files raised agent cost by over 20% and not success. Use `-w` for whole words, because `\b` finds nothing in `git grep` on macOS. The cost is that a vague name finds too much: `run` gave 275 lines in one project, `unit_trust` four.

```text
file(subject, kind)   git ls-files "*<subject>*<kind>.*"
defined(name)         git grep -nwE "(def|class|function|const|type|interface) <name>"
used(name)            git grep -nw "<name>"
tests(name)           git grep -lw "<name>" -- "*test*"
```

KEEP_GENERATED_CODE_APART — Keep generated code under a folder or name part that says so, such as `generated/` or `.gen.ts`, never beside hand-written files.
Then one glob excludes it from lint, coverage and review. If you put it beside hand-written files with no marker, someone may edit a file the next run overwrites. In a study, a generated API client and a generated auth schema sat that way, so every tool needed its own exclude. The cost is an import path that names the generator's output folder.

GROW_MODULES_WHEN_NEEDED — Grow a module into sub-modules only when its folder no longer fits on one screen.
A folder that fits on one screen can still be read at a glance. If you nest in advance, you add paths to learn and imports to keep, for code that may never come.

CHECK_EVERY_TEST_FILE_RUNS — Fail CI when a test file on disk is missing from the test runner's own list of collected tests.
Comparing files with `vitest list`, `pytest --collect-only -q`, `go test -list .` or `cargo test -- --list` found every skipped file. If you misname a test file, it is skipped with no warning. Of 23 seeded files, Vitest, Jest, Playwright, pytest, `go test` and Cargo skipped 9, such as `login.e2e.ts`, `tests_login.py` and `tests/integration/login.rs`. Two fresh agents set up CI without this check; the cost is one short script per runner.

# Output Shape

SHAPE_MODULE_FOLDERS — Shape each module folder as its README when it needs one, its entry file, its code and tests named by topic, and its open work files.

```text
src/<pkg>/search/
  README.md              purpose, public surface, decisions
  __init__.py            the public surface
  search_query.py
  test_search_query.py
  tag-filter.intent.md   open work
```

# Validation

SPLIT_BY_CONCEPT_CHECK — Confirm a feature's change touches one module, or names in its intent why it spans more.
EXPOSE_ONE_PUBLIC_SURFACE_CHECK — Confirm no import reaches past another module's entry file.
GIVE_EACH_MODULE_A_README_CHECK — Confirm each README in a touched module still matches its code and says something the code does not.
MAKE_FILE_NAMES_SPECIFIC_CHECK — Run `git ls-files | sed 's|.*/||' | sort | uniq -d`, and confirm it lists only names a tool or framework fixes, and copies kept on purpose.
SEARCH_NAMES_BEFORE_OPENING_CHECK — Confirm no instruction file lists the project's files, and that `used(name)` was run for each renamed or changed public name.
KEEP_GENERATED_CODE_APART_CHECK — Confirm one glob selects every generated file and no hand-written one.
CHECK_EVERY_TEST_FILE_RUNS_CHECK — Run the CI's collection check after adding a misnamed test file, and confirm it fails.
