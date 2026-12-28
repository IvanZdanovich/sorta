# Choice of mypy, pyright, Pyrefly, or ty

CHECKER_JUDGED_BY_PYTHON_TYPING_CONFORMANCE — Look up the official results, since the numbers move each release.
Wrong: follow a blog ranking. It is often one release old, and ranks a good checker last.
Check: the choice cites the results, not a blog.
Why: in 2026, mypy was fully conformant on 82 of 146 tests, pyright 131, ty 133, pyrefly 139, and zuban 146. Pyrefly is stable since 1.0 in May 2026, and ty is still a 0.0.x beta.

DEPRECATED_API_IS_ERROR_IN_GATE_CHECKER — Code models emit deprecated APIs systematically, and most checkers hide them by default, as below.
Wrong: keep the defaults. mypy has the check off, pyright shows only a hint, and pyrefly's text output hides warnings.
Check: Run the gate type checker on a planted `.dict()` call on a Pydantic model, and confirm it exits non-zero.
Why: zuban with the code on caught `.dict()` but missed `@app.on_event`.

```text
pyright, basedpyright   reportDeprecated = "error"
mypy                    enable_error_code = ["deprecated"]
ty                      [tool.ty.rules] deprecated = "error"
pyrefly                 --error deprecated
```

PYDANTIC_INIT_TYPED_TRUE_AND_RECORDED — Set it under `[tool.pydantic-mypy]`; tests then flag some valid string coercions.
Wrong: leave it out. `Order(id="seven")` with `id: int` passes in mypy's plugin default, and a new checker changes that silently.
Check: the Pydantic constructor policy is set in config and written down.
Why: pyright and zuban report it, and pyrefly's lax mode does not.

NEW_CHECKER_PER_PACKAGE_WITH_BASELINE_OLD_STILL_GATES — Two checkers then run for a while.
Wrong: switch the whole repo at once. Hundreds of new errors block all work.
Check: the old gate stays until every package is moved.
Why: on a mypy-clean 200,000-line service, pyright reported 503 errors, ty 806, and zuban 509, over SQLAlchemy and Pydantic patterns. Pyrefly reads `[tool.mypy]` and showed only 9.

PYREFLY_OR_TY_ADVISORY_AFTER_EDIT_GATE_IN_CI — Promote the fast one only after you triage where the two disagree.
Wrong: count on warm mypy at 0.68 seconds. Fresh agent sandboxes and CI runners start cold.
Check: the after-edit check ends in about a second.
Why: on 200,000 lines, ty took 0.37 seconds and pyrefly 0.66, against 25 for cold mypy and 13 for pyright. Warm mypy took 0.68, but fresh sandboxes start cold.
