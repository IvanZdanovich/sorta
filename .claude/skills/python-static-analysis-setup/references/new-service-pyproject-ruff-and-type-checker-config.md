# New service `pyproject.toml`: Ruff and type checker

Versions were current on 2026-10-17: ruff 0.17.1, pyright 1.1.414, import-linter 2.15, deptry 0.25.1, semgrep CE 1.181.0, uv 0.12.1. Read the installed versions first and refresh the pins before copying.

Replace `app`, `app.main`, `app.api`, and `app.domain` with the project's own packages.

```toml
# pyproject.toml
[dependency-groups]
dev = ["ruff==0.17.1", "pyright==1.1.414", "import-linter==2.15", "deptry==0.25.1"]

[tool.ruff.lint]
# extend-select keeps ruff's default set (407 rules since 0.17.0); select would replace it.
extend-select = ["ASYNC", "FAST", "S", "B", "UP", "RUF", "PERF", "DTZ"]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101"]

[tool.pyright]
typeCheckingMode = "standard"
reportDeprecated = "error"
reportUnnecessaryTypeIgnoreComment = "error"

[tool.importlinter]
root_package = "app"
# Without this, a forbidden contract on fastapi or starlette is a config error.
include_external_packages = true

[[tool.importlinter.contracts]]
name = "Domain stays free of the web framework"
type = "forbidden"
source_modules = ["app.domain"]
forbidden_modules = ["fastapi", "starlette"]

[[tool.importlinter.contracts]]
name = "Layers"
type = "layers"
layers = ["app.main", "app.api", "app.domain"]

[[tool.importlinter.contracts]]
name = "Domain modules do not cycle"
type = "acyclic_siblings"
ancestors = ["app.domain"]
```

If the project gates on mypy instead of pyright, use these settings in place of the `[tool.pyright]` table:

```toml
[tool.mypy]
plugins = ["pydantic.mypy"]
enable_error_code = ["deprecated"]
warn_unused_ignores = true

[tool.pydantic-mypy]
init_typed = true
```

## CI order

Each step fails the job. Fast steps come first, so a cheap failure is reported before a slow step runs.

```text
ruff format --check . && ruff check .                     # about 0.1 s
python <scripts-dir>/check_async_blocking.py app           # milliseconds
pyright app                                                # seconds
lint-imports && deptry .                                   # under 1 s
uvx semgrep==1.181.0 scan --error --metrics off --config p/python --config <scripts-dir>/semgrep-rules.yaml app/
uv audit --frozen                                          # also weekly on a schedule
```

## Where each check runs

```text
Editor          ruff and the type checker's language server
Pre-commit      ruff format and ruff check only (under one second)
Agent hook      ruff on the edited file, then pyrefly check or ty check (advisory)
CI on push      every step above, in that order
Weekly          uv audit --frozen
```

## Migrating an existing service

Make each step its own change, with its fixes:

1. Pin ruff, then upgrade it across 0.16 on its own.
2. Replace `select` with `extend-select`.
3. Add `ASYNC`, `FAST`, and `S`, fixing each or recording existing findings with `ruff check --add-noqa`.
4. Turn deprecations into errors in the existing type checker.
5. Add the import contracts, scoped to the domain package.
6. Add the async blocking check and the semgrep taint rule.
7. Add the lockfile audit.
8. Only then consider a different type checker, as a separate migration.

## Gaps no static check here covers

```text
Gap                                              What covers it instead
Chained sync client, httpx.Client().get(...)     event-loop lag metric; asyncio debug mode in tests
Blocking helper in another module                event-loop lag metric; load test with concurrent requests
Blocking inside C extensions or libraries        event-loop lag metric; py-spy during a load test
Request data crossing modules to a sink          CodeQL or semgrep Pro; endpoint fuzzing
Wrong-tenant or missing authorization checks     per-endpoint authorization tests; project AST rules
N+1 queries and unbounded result sets            query-count assertions in tests
Whether a vulnerable dependency path is reached  manual triage; upgrade policy
```
