"""Confirm that each given test is red: collected, run, and failed on its own assertion or exception.

Usage: python check_red.py tests/test_x.py::test_new [more node ids] [-- extra pytest args]
Exit 0 when every node id failed; exit 1 and name each id that passed, was skipped, xfailed, errored
in setup, or was not collected. Uses pytest's JUnit XML report, so it needs only pytest.
"""

import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> int:
    args = sys.argv[1:]
    extra = args[args.index("--") + 1 :] if "--" in args else []
    ids = args[: args.index("--")] if "--" in args else args
    if not ids:
        print(__doc__)
        return 2
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "red.xml"
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                *ids,
                "-p",
                "no:randomly",
                "-p",
                "no:cacheprovider",
                "-q",
                f"--junitxml={report}",
                *extra,
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode in (4, 5) or not report.exists():
            print(f"NOT RED: pytest exit {proc.returncode} (4 = node id not found, 5 = no test ran)")
            print(proc.stdout[-800:] + proc.stderr[-800:])
            return 1
        cases = ET.parse(report).getroot().iter("testcase")
        seen, bad = 0, []
        for case in cases:
            seen += 1
            name = f"{case.get('classname')}::{case.get('name')}"
            failure, error, skipped = case.find("failure"), case.find("error"), case.find("skipped")
            if failure is not None:
                print(f"RED      {name}: {(failure.get('message') or '').splitlines()[0][:120]}")
            elif error is not None:
                bad.append(name)
                print(
                    f"NOT RED  {name}: error in setup or teardown, not in the test: {(error.get('message') or '')[:120]}"
                )
            elif skipped is not None:
                bad.append(name)
                print(f"NOT RED  {name}: skipped or xfail ({(skipped.get('message') or '')[:80]})")
            else:
                bad.append(name)
                print(f"NOT RED  {name}: passed without the change, so it cannot detect the missing behaviour")
        if seen < len(ids):
            print(f"NOT RED: {len(ids)} ids given, {seen} test cases ran")
            return 1
        return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
