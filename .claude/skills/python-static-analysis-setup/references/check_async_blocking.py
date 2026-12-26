#!/usr/bin/env python3
"""A project-specific blocking-call check that ruff, flake8-async and semgrep CE cannot express.

    check_async_blocking.py <path>...

Reports, inside every `async def` (not inside functions or lambdas nested in it, which may run
in a thread, as `asyncio.to_thread(lambda: helper())` does):
  BLK000  a file that does not parse, so it was not checked
  BLK001  a call on a parameter typed as a sync SQLAlchemy `Session` (plain, dotted,
          `Annotated[Session, ...]`, `Session | None` or `Optional[Session]`)
  BLK002  a call to a same-module sync function whose body makes a known blocking call

Known blocking calls are resolved through imports, so `import requests as r` and
`from time import sleep` are followed. BLK002 is one level deep and module-local by design: it
follows the case agents write most (a sync helper extracted from an async endpoint) without
becoming a call-graph analyser. Virtualenv, cache and dependency folders are skipped.
Exit status is 1 when anything is reported and 2 when a path does not exist or matches no file.
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

BLOCKING = {
    ("time", "sleep"),
    ("requests", "get"),
    ("requests", "post"),
    ("requests", "put"),
    ("requests", "patch"),
    ("requests", "delete"),
    ("requests", "request"),
    ("subprocess", "run"),
    ("subprocess", "call"),
    ("subprocess", "check_output"),
    ("httpx", "get"),
    ("httpx", "post"),
}
SYNC_SESSION = "Session"
SKIPPED_DIRS = {".venv", "venv", ".tox", ".nox", "site-packages", "node_modules", ".git", "__pycache__", ".mypy_cache"}
NESTED = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)


def imports(tree: ast.Module) -> dict[str, tuple[str, str | None]]:
    """Map each local name to the (module, attribute) it was imported as."""
    names: dict[str, tuple[str, str | None]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                names[a.asname or a.name.split(".")[0]] = (a.name if a.asname else a.name.split(".")[0], None)
        elif isinstance(node, ast.ImportFrom) and node.module:
            for a in node.names:
                names[a.asname or a.name] = (node.module.split(".")[0], a.name)
    return names


def resolved(func: ast.expr, names: dict[str, tuple[str, str | None]]) -> tuple[str, str] | None:
    """The (module, function) a call target refers to, following import aliases."""
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        module, attr = names.get(func.value.id, (func.value.id, None))
        return (module, func.attr) if attr is None else None
    if isinstance(func, ast.Name) and func.id in names:
        module, attr = names[func.id]
        return (module, attr) if attr else None
    return None


def is_blocking(call: ast.Call, names: dict[str, tuple[str, str | None]]) -> bool:
    return resolved(call.func, names) in BLOCKING or (isinstance(call.func, ast.Name) and call.func.id == "open")


def is_session(annotation: ast.expr | None) -> bool:
    if isinstance(annotation, ast.Name):
        return annotation.id == SYNC_SESSION
    if isinstance(annotation, ast.Attribute):
        return annotation.attr == SYNC_SESSION
    if isinstance(annotation, ast.BinOp) and isinstance(annotation.op, ast.BitOr):
        return is_session(annotation.left) or is_session(annotation.right)
    if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
        try:
            return is_session(ast.parse(annotation.value, mode="eval").body)
        except SyntaxError:
            return False
    if isinstance(annotation, ast.Subscript):
        wrapper = (
            annotation.value.attr
            if isinstance(annotation.value, ast.Attribute)
            else getattr(annotation.value, "id", "")
        )
        if wrapper in {"Annotated", "Optional"}:
            first = annotation.slice.elts[0] if isinstance(annotation.slice, ast.Tuple) else annotation.slice
            return is_session(first)
    return False


def own_calls(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> Iterator[ast.Call]:
    """Calls in a function's own body, leaving out nested functions, lambdas and classes."""
    stack: list[ast.AST] = list(fn.body)
    while stack:
        node = stack.pop()
        if isinstance(node, NESTED):
            continue
        if isinstance(node, ast.Call):
            yield node
        stack.extend(ast.iter_child_nodes(node))


def blocking_helpers(tree: ast.Module, names: dict[str, tuple[str, str | None]]) -> set[str]:
    return {
        fn.name
        for fn in tree.body
        if isinstance(fn, ast.FunctionDef) and any(is_blocking(c, names) for c in own_calls(fn))
    }


def check(path: Path) -> list[str]:
    try:
        tree = ast.parse(path.read_text(), filename=str(path))
    except (SyntaxError, UnicodeDecodeError) as err:
        return [f"{path}:{getattr(err, 'lineno', 1) or 1}:1: BLK000 not checked: {err}"]
    names = imports(tree)
    helpers = blocking_helpers(tree, names)
    found = []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.AsyncFunctionDef):
            continue
        args = fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs
        sessions = {a.arg for a in args if is_session(a.annotation)}
        for call in sorted(own_calls(fn), key=lambda c: (c.lineno, c.col_offset)):
            target = call.func
            if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id in sessions:
                found.append(
                    f"{path}:{call.lineno}:{call.col_offset + 1}: BLK001 sync Session.{target.attr}() blocks the event loop in async def {fn.name}"
                )
            if isinstance(target, ast.Name) and target.id in helpers:
                found.append(
                    f"{path}:{call.lineno}:{call.col_offset + 1}: BLK002 {target.id}() makes a blocking call and is called from async def {fn.name}"
                )
    return found


def python_files(arg: str) -> list[Path]:
    path = Path(arg)
    if path.is_file():
        return [path]
    return [p for p in path.rglob("*.py") if not SKIPPED_DIRS.intersection(p.relative_to(path).parts[:-1])]


def main(argv: list[str]) -> int:
    missing = [arg for arg in argv if not Path(arg).exists()]
    if missing:
        print(f"check_async_blocking: no such path: {', '.join(missing)}", file=sys.stderr)
        return 2
    paths = [p for arg in argv for p in python_files(arg)]
    if not paths:
        print("check_async_blocking: no Python files matched", file=sys.stderr)
        return 2
    found = [line for p in sorted(paths) for line in check(p)]
    if found:
        print("\n".join(found))
    print(f"files checked: {len(paths)}")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
