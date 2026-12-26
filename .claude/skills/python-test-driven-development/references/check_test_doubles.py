"""Flag test doubles that make tests brittle or blind.

Usage: python check_test_doubles.py tests/ [more paths]
Reports, per line:
  PRIVATE_PATCH  patch()/mocker.patch()/patch.object() whose target names a `_private` attribute
  BARE_MOCK      Mock()/MagicMock() built with no spec, spec_set, or wraps argument
Exit 1 when anything is found. Standard library only.
"""

import ast
import sys
from pathlib import Path

PATCHERS = {"patch", "object"}
MOCKS = {"Mock", "MagicMock", "AsyncMock", "NonCallableMock"}
SPEC_KEYS = {"spec", "spec_set", "wraps"}


def call_name(node: ast.Call) -> str:
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return ""


def private_target(node: ast.Call) -> str | None:
    name = call_name(node)
    if name == "patch" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
        target = node.args[0].value
        if any(part.startswith("_") and not part.startswith("__") for part in target.split(".")):
            return target
    if name == "object" and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
        attr = str(node.args[1].value)
        if attr.startswith("_") and not attr.startswith("__"):
            return attr
    return None


def check(path: Path) -> list[str]:
    found = []
    tree = ast.parse(path.read_text(), filename=str(path))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        target = private_target(node)
        if target:
            found.append(f"{path}:{node.lineno}: PRIVATE_PATCH {target}")
        if call_name(node) in MOCKS and not node.args and not any(k.arg in SPEC_KEYS for k in node.keywords):
            found.append(f"{path}:{node.lineno}: BARE_MOCK {call_name(node)}() has no spec")
    return found


def main() -> int:
    paths = [Path(p) for p in sys.argv[1:]] or [Path("tests")]
    files = [f for p in paths for f in ([p] if p.is_file() else sorted(p.rglob("*.py")))]
    if not files:
        print("no Python files found under", *paths)
        return 2
    found = [line for f in files for line in check(f)]
    print("\n".join(found) if found else f"clean: {len(files)} files")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
