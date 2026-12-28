---
name: python-data-oriented-programming
description: Use when writing or testing Python numerical, simulation, or data-pipeline code test-first in a functional-core, data-oriented style - pure NumPy, Arrow, or Polars array transforms, Structure-of-Arrays columns, dtype and layout tests, and hypothesis properties. Not for plain Python code; use python-functional-programming.
---

# Intent

Produce pure array transforms over hot columns, each pinned by layout and behaviour tests written before the code.
When entries conflict or none applies, choose purity in the core and speed only in the shell that owns the buffers.

# Steps

FLOW: CLASSIFY → PIN → FAIL → PASS → REFACTOR ↺ FAIL → WIRE → VALIDATE

CLASSIFY — Classify each record type as hot or cold by counting its rows and how often each tick touches it.
Done when every record type is marked hot or cold. If you skip this, columns spread to cold code under `COLUMNS_ONLY_FOR_BATCHES_OF_1000_PLUS_ROWS` and object lists stay in the hot path.

PIN — Pin each column's dtype, shape, and contiguity in a test, then write the constructor that makes it pass.
Done when the layout tests pass. A layout decided later arrives through whatever dtype the first loader produced, usually `float64` or `object`.

FAIL — Fail first with a behaviour test using read-only inputs, an exact small example, and a `hypothesis` property.
Done when the test is seen failing for the right reason. A test never seen failing may assert nothing, which is common with `allclose` tolerances set too wide.

PASS — Pass the test by writing the core function as a pure vector expression.
Done when the test passes with no Python loop in the core. Reaching for a loop to pass fastest forces a second rewrite into array expressions.

REFACTOR — Refactor away loops, temporaries, and dtype promotions while the tests stay green.
Done when the tests still pass and no promotion remains, returning to FAIL for the next function. Without the tests in place, a vectorizing rewrite silently changes edge behaviour for empty arrays and NaN.

WIRE — Wire I/O, persistence, row compaction, and any `out=` buffer reuse into the outer layer only.
Done when the core holds none of them. If they leak into the core, they bring back the shared state and mocks the functional core exists to remove.

VALIDATE — Validate the code by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# References

| Situation                                                                        | File                                                                 |
| -------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| Working on tables, step-dependent loops, string keys, or data larger than memory | `references/polars-duckdb-numba-and-categorical-columns.md`          |
| Writing layout, behaviour, or property tests for a core function                 | `references/numpy-dtype-memory-sharing-and-float-tolerance-tests.md` |

# Reasoning Principles

IN_PLACE_WRITE_ONLY_IN_SHELL_OUT_BUFFER — The shell owns the `out=` buffer; everywhere else, immutability wins a clash with speed.
Wrong: return fresh arrays everywhere. A hot loop allocates on every tick. If you write in place everywhere, logic hides behind shared buffers no test can isolate.
Check: no core function takes an `out=` parameter.

HOT_RECORDS_ONE_ARRAY_PER_FIELD — Each Python object is a separate heap allocation with a refcount and a header.
Wrong: keep a `list` of instances. A 100,000-row pass chases pointers and runs 50 to 100 times slower than one array kernel.
Check: no hot store is a `list` of dataclass or class instances.

COLUMNS_ONLY_FOR_BATCHES_OF_1000_PLUS_ROWS — Keep the rest as `@dataclass(frozen=True, slots=True)`.
Wrong: turn config, request objects, and one-off records into arrays. You gain index bookkeeping and off-by-one bugs with no measurable speedup.
Check: config, request objects, and one-off records are still dataclasses.

MISSING_VALUE_MEANING_WRITTEN_PER_COLUMN_BEFORE_MATH — Drop the row, bridge the gap, or count it.
Wrong: leave it to the default. Totals are wrong in silence: `diff` beside one gap loses the time on both sides.
Check: Run each total and filter on input with a gap and with a group of only missing values, and confirm the hand-worked result.
Why: a Polars sum skips null, and a NumPy sum turns to NaN. `~(x >= 2)` keeps NaN rows in NumPy, and Polars drops null rows.

CORE_RETURNS_NEW_ARRAY_INPUTS_UNTOUCHED — Untouched inputs stay safe for the caller and later stages.
Wrong: write in place inside the core. You change a buffer they still read, so tests pass alone and fail by run order.
Check: no core function writes into an input array.

SIDE_EFFECTS_AS_FROZEN_RECORDS_NOT_MOCKS — Return a frozen dataclass or a `NamedTuple`, and assert on it.
Wrong: patch with mocks. They pin call signatures instead of outcomes and break on every refactor. They also let a new effect ship with no test noticing it.
Check: no core test uses `unittest.mock` or `monkeypatch`.

REMOVAL_AS_KEEP_MASK_COMPACTED_ONCE_IN_SHELL — Return a boolean mask or an index array; the shell applies it to every column at once.
Wrong: delete rows column by column inside the core. The columns have unequal length the moment one step fails.
Check: no core function deletes rows.

# Output Shape

CORE_SIGNATURE_NDARRAY_AND_SCALARS_NO_STATE_OBJECT — Use `np.ndarray` or `npt.NDArray[np.float32]`, so the signature shows which columns the logic reads.
Wrong: use a method on a stateful object. That object enters every test and those columns are hidden.
Check: no core function is a method on an object with state.

EQUAL_1D_SHAPES_ASSERTED_AT_CORE_ENTRY — The assert stops mismatched columns before any math, as below; `python -O` removes it.
Wrong: skip it. Broadcasting turns an `(n,)` column and an `(n, 1)` column into an `(n, n)` result with no error.
Check: every function with two or more columns has it.

```python
def step_positions(x: npt.NDArray[np.float32], vx: npt.NDArray[np.float32], dt: float) -> npt.NDArray[np.float32]:
    assert x.shape == vx.shape and x.ndim == 1, (x.shape, vx.shape)
    return x + vx * np.float32(dt)
```

ASCONTIGUOUSARRAY_ONCE_IN_SHELL — Convert strided or transposed input there with `np.ascontiguousarray`.
Wrong: pass a strided array on. Every C kernel copies it into a temporary buffer each time. The slowdown shows up nowhere in the results.
Check: layout tests assert `flags.c_contiguous`.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
LOOP_CHECK — Confirm no core function iterates rows with a Python loop, `np.vectorize`, `apply`, or `map_elements`, outside a function compiled with `@njit`.
ORDER_CHECK — Confirm each layout and behaviour test was seen failing before its implementation existed.
BUILD_CHECK — Run `pytest` with `-W error` and confirm it passes with no warnings.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
