# import-linter, Tach, deptry, and Vulture

DOMAIN_IMPORTS_NO_FASTAPI_OR_STARLETTE — Use an import-linter `forbidden` contract with `include_external_packages = true`.
Wrong: rely on a README comment. It does not stop the import.
Check: Run `lint-imports` with a planted `import fastapi` in the domain package, and confirm it fails.

DOMAIN_CYCLES_FAIL_BY_ACYCLIC_SIBLINGS — This is an import-linter contract; move shared code down into a lower module.
Wrong: declare Tach with one module per package. It can hide a cycle. It hid the seeded cycle completely, and found it only once modules were declared per file.
Check: a planted cycle fails.

TACH_CHECK_EXTERNAL_BESIDE_TACH_CHECK — Only `check-external` reports `cannot_depend_on_external` bans.
Wrong: run `tach check` alone. It passes while the ban is broken.
Check: CI runs `tach check-external` wherever it runs `tach check`.

DEPTRY_FAILS_CI_ON_UNUSED_OR_UNDECLARED — Undeclared means imported but only declared through another package.
Wrong: leave that undeclared. The import breaks when FastAPI drops it. If you keep unused declarations, they widen the attack surface.
Check: deptry runs in CI and exits 0.
Why: it flagged `pydantic` imported while only `fastapi` was declared.

VULTURE_IGNORES_ROUTE_DECORATORS — Pass `--ignore-decorators "@router.*" "@app.*"`, or keep vulture out of the gate.
Wrong: run vulture without the flag. It reports every route as unused.
Check: no registered route is reported.
Why: without the flag it gave 31 false alarms for 1 real dead function.

AST_CHECK_WHEN_REVIEW_CAUGHT_NEVER_X_INSIDE_Y_TWICE — Write a small Python `ast` script, and test it.
Wrong: reach for another tool. Ruff has no plugin system, and semgrep cannot tell a decorated `async def` from a decorated `def`.
Check: the script fails on a planted case.
Why: one production service enforces four domain rules in 713 lines that run in 1.6 seconds.
