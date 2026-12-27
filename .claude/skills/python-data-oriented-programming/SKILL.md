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
Done when every record type is marked hot or cold. If you skip this, columns spread to cold code under `USE_COLUMNS_ONLY_FOR_BATCHES` and object lists stay in the hot path.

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

# Reasoning Principles

SETTLE_SPEED_CLASHES_IN_SHELL — Settle a clash between immutability and speed in favour of speed only in the shell, through an `out=` buffer the shell owns.
A buffer that the shell owns keeps in-place writes out of the logic. If you return fresh arrays everywhere, a hot loop allocates on every tick. If you write in place everywhere, logic hides behind shared buffers no test can isolate. The cost is two styles in one codebase and a line between them to defend.

STORE_HOT_RECORDS_AS_COLUMNS — Store hot records as one array per field rather than a `list` of dataclass or class instances.
Each Python object is a separate heap allocation with a refcount and a header. If you keep a `list` of instances, a 100,000-row pass chases pointers and runs 50 to 100 times slower than one array kernel. The cost is index bookkeeping, and one record is no longer one object.

USE_COLUMNS_ONLY_FOR_BATCHES — Use columnar arrays only for data processed in batches of 1,000 rows or more, and keep the rest as `@dataclass(frozen=True, slots=True)`.
Arrays help data that is processed in large batches. If you turn config, request objects, and one-off records into arrays, you gain index bookkeeping and off-by-one bugs with no measurable speedup.

KEEP_TABLE_JOBS_IN_POLARS — Keep a job that loads, filters, joins, and groups a table in Polars expressions from start to end.
Polars keeps names, types, and missing values with each column. If you unpack the table into NumPy arrays, you rebuild sorting and grouping by hand. On 5 million rows this saved under half a second, and one of two such versions lost 2% of the energy total. Use NumPy columns for state that changes every tick, as in a simulation. The cost is two styles in a project that has both.

COMPILE_STEP_DEPENDENT_LOOPS — Compile a loop whose each step needs the step before with Numba `@njit`, once no built-in such as `ewm_mean` or `cum_sum` fits.
A built-in needs no compile step. For one pass over 5 million rows, `ewm_mean` took 0.04 seconds, and Numba 0.33 with its compile. A balance with a floor and a ceiling has no built-in. If you leave that loop in Python, it takes 0.57 seconds a pass, against 0.01 compiled. The cost is code limited to what Numba supports.

DECIDE_EACH_MISSING_VALUE — Decide for each column what a missing value means, and write it in the code before the first sum or comparison.
Libraries differ and raise no error. A Polars sum skips null, and a NumPy sum turns to NaN. `~(x >= 2)` keeps NaN rows in NumPy, and Polars drops null rows. If you leave it to the default, totals are wrong in silence: `diff` beside one gap loses the time on both sides. Drop the row, bridge the gap, or count it. The cost is one decision per column.

STORE_REPEATED_KEYS_AS_CODES — Store a string column with few distinct values as a categorical or dictionary-encoded column.
Each row then holds a small integer instead of a pointer to a Python string. One test cut memory 30 times and grouping time 4 times. The cost is a conversion at load, and an error when a new value arrives that the column does not list.

RUN_ON_ONE_MACHINE_FIRST — Run data that outgrows memory through a lazy single-machine engine such as Polars `scan_parquet` or DuckDB before reaching for a cluster.
These engines read only the needed columns and rows, and spill to disk. If you reach for a cluster at 100 GB or below, it may be much slower. Published runs show cluster tools many times slower than one large machine. The cost is a ceiling at one machine's disk and cores.

RETURN_NEW_ARRAYS_FROM_CORE — Return a new array from every core function and leave its inputs untouched.
Untouched inputs stay safe for the caller and later stages. If you write in place inside the core, you change a buffer they still read, so tests pass alone and fail by run order. The cost is one allocation per call, which the shell's `out=` buffer removes where a profiler shows it.

RETURN_EFFECTS_AS_RECORDS — Return side effects as frozen dataclass or `NamedTuple` records and assert on them, rather than patching with `unittest.mock`.
A record lets a test assert on the outcome. If you patch with mocks, they pin call signatures instead of outcomes and break on every refactor. They also let a new effect ship with no test noticing it. The cost is a shell that must interpret each record.

RETURN_MASKS_FOR_REMOVAL — Return a boolean keep mask or an index array for rows to drop or add, and compact the columns once in the shell.
The shell can then apply one mask to every column at once. If you delete rows column by column inside the core, the columns have unequal length the moment one step fails. The cost is dead rows carried until the shell compacts.

# Output Shape

TYPE_CORE_AS_ARRAYS — Type each core function's parameters and return as `np.ndarray` or `npt.NDArray[np.float32]` plus scalars, with no class instance holding state.
Array and scalar parameters show which columns the logic reads. If you use a method on a stateful object, that object enters every test and those columns are hidden. The cost is long parameter lists when a function reads many columns.

SET_TEST_INPUTS_READONLY — Set `flags.writeable = False` on every input array in core tests.
An accidental `arr += 1` then raises `ValueError` in the test; the flag guards only that handle, so the owner can still write. If you leave inputs writeable, that write can corrupt a shared column later. The cost is one line per input array in each test.

ASSERT_OUTPUT_NOT_ALIASED — Assert `not np.shares_memory(result, arg)` for each input when a core function returns an array.
Basic slicing and `reshape` return views. If you skip this check, a "new" result can alias its input, and a later write through either corrupts both.

ASSERT_OUTPUT_DTYPE — Assert the output dtype in every behaviour test, not just the input dtype.
Mixing a `float32` column with a `float64` array or a NumPy `float64` scalar promotes the result to `float64`. If you check only the input dtype, memory traffic can double while every value is still correct.

CHECK_COLUMN_SHAPES_AT_ENTRY — Check at core entry that every column passed together has the same 1-D shape.
The check stops mismatched columns before any math runs. If you skip it, broadcasting turns an `(n,)` column and an `(n, 1)` column into an `(n, n)` result with no error. The cost is an assert on every call, which `python -O` removes.

```python
def step_positions(x: npt.NDArray[np.float32], vx: npt.NDArray[np.float32], dt: float) -> npt.NDArray[np.float32]:
    assert x.shape == vx.shape and x.ndim == 1, (x.shape, vx.shape)
    return x + vx * np.float32(dt)
```

CONVERT_TO_CONTIGUOUS_IN_SHELL — Convert strided or transposed input with `np.ascontiguousarray` once in the shell, and assert `flags.c_contiguous` in layout tests.
One conversion in the shell replaces a copy on each call. If you pass a strided array on, every C kernel copies it into a temporary buffer each time. The slowdown shows up nowhere in the results. The cost is one full copy of the input.

PASS_WIDTH_32_FOR_FLOAT32 — Pass `width=32` to `st.floats` when the `hypothesis` array dtype is `float32`.
The setting matches the generated values to the array dtype. If you leave it out, hypothesis generates `float64` values that `float32` cannot represent and fails the test on generation rather than on the property.

GIVE_ALLCLOSE_AN_ATOL — Give `np.testing.assert_allclose` an `atol` scaled to the input magnitude when comparing differences of large `float32` values.
Cancellation such as `(x + v) - x` near `1e5` needs an absolute tolerance. If you use a relative tolerance alone, the test fails, and the usual reaction is to loosen `rtol` until it checks nothing.

TEST_EMPTY_ONE_AND_NAN — Test every core function on empty, length-1, and all-NaN inputs.
Reductions such as `argmax` raise on empty arrays, and `np.mean` warns and returns NaN. If you test only hand-picked examples of 3 to 10 rows, you never reach either. The cost is three more cases per function.

# Validation

LOOP_CHECK — Confirm no core function iterates rows with a Python loop, `np.vectorize`, `apply`, or `map_elements`, outside a function compiled with `@njit`.
KEEP_TABLE_JOBS_IN_POLARS_CHECK — Confirm no table job leaves Polars for NumPy without a measurement on input of production size.
DECIDE_EACH_MISSING_VALUE_CHECK — Run each total and filter on input with a gap and with a group of only missing values, and confirm the hand-worked result.
STORE_REPEATED_KEYS_AS_CODES_CHECK — Verify no hot string column with few distinct values is stored as `object` or plain strings.
RUN_ON_ONE_MACHINE_FIRST_CHECK — Confirm no cluster tool was added for data that one machine's lazy engine can process.
COLUMN_CHECK — Verify no hot record store is a `list` of objects and that cold data stayed as frozen dataclasses.
PURITY_CHECK — Confirm no core function writes into an input array or takes an `out=` parameter.
EFFECT_CHECK — Verify side effects reach tests as records and no core test uses `unittest.mock` or `monkeypatch`.
READ_ONLY_CHECK — Verify every core test locks its input arrays with `flags.writeable = False`.
ALIAS_CHECK — Confirm each array-returning core function has a `np.shares_memory` assertion against its inputs.
DTYPE_CHECK — Verify every behaviour test asserts the output dtype.
SHAPE_CHECK — Confirm every function taking two or more columns asserts equal 1-D shapes at entry.
PROPERTY_CHECK — Confirm each core function has a `hypothesis` property whose `float32` strategies set `width=32`.
EDGE_CHECK — Confirm each core function is tested on empty, length-1, and all-NaN inputs.
ORDER_CHECK — Confirm each layout and behaviour test was seen failing before its implementation existed.
BUILD_CHECK — Run `pytest` with `-W error` and confirm it passes with no warnings.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
