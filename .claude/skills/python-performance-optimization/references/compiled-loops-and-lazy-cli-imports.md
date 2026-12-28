# Compiled loops and lazy CLI imports

COMPILED_LIBRARY_BEFORE_OWN_EXTENSION — Try `orjson`, NumPy, Polars, or DuckDB, which ship ready-built packages.
Wrong: write your own Rust or C extension. You add a second language and a build for every Python version and platform.
Check: an own extension names the library that was too slow.

WHOLE_LOOP_IN_NATIVE_CODE_NOT_ONE_CALL_PER_ITEM — Lay the data out as arrays or bytes before the call.
Wrong: call a native function a million times from a Python loop. It loses most of its gain.
Check: the native function takes the whole batch.

CLI_HEAVY_IMPORT_IN_ITS_COMMAND_AFTER_IMPORTTIME — Measure first with `python -X importtime`.
Wrong: defer imports in a long-running service. A missing module no longer fails at start.
Check: the start time fell in the same measurement.
Why: one tool's `--help` fell from 104 ms to 36 ms this way.
