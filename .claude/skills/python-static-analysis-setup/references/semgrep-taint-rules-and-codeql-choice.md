# Semgrep taint rules and CodeQL choice

SEMGREP_BY_UVX_NOT_PROJECT_DEPENDENCY — Run `uvx semgrep==<version>`, which resolves apart from the project.
Wrong: add semgrep 1.181 to the project. It pins `opentelemetry-api<1.38`, and FastAPI 0.143.2 needs 1.44 or later, so the resolver refuses.
Check: the lockfile does not hold semgrep.
Why: semgrep 1.181 pins `opentelemetry-api<1.38`, and FastAPI 0.143.2 needs 1.44 or later.

TAINT_RULE_ROUTE_PARAM_TO_URL_AND_PATH — Start from `references/semgrep-rules.yaml`; the free engine stops at the function boundary.
Wrong: rely on the public registry. It has one FastAPI rule, wildcard CORS, and FastAPI modelling is a paid Pro feature.
Check: the rule fires on a planted case.
Why: the shipped rule caught SSRF and path traversal that no other tool reported. The public registry has one FastAPI rule, wildcard CORS.

CODEQL_OR_SEMGREP_PRO_FOR_CROSS_MODULE_TAINT — Use it in a service handling money, credentials, or tenant data.
Wrong: rely on the free semgrep engine. It sees taint only inside one function. A value passed to a helper module reaches the sink unseen.
Check: request data that crosses modules is scanned.
Why: CodeQL models FastAPI request parameters, but this study did not measure its recall.
