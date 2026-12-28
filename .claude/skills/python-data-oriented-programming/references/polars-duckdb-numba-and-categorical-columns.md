# Polars, DuckDB, Numba, and categorical columns

TABLE_JOB_STAYS_IN_POLARS_EXPRESSIONS — Polars keeps names, types, and missing values; use NumPy columns for state that changes every tick.
Wrong: unpack the table into NumPy arrays. You rebuild sorting and grouping by hand. On 5 million rows this saved under half a second, and one of two such versions lost 2% of the energy total.
Check: no table job leaves Polars for NumPy without a measurement on input of production size.
Why: on 5 million rows, NumPy saved under half a second.

STEP_DEPENDENT_LOOP_BY_BUILT_IN_ELSE_NUMBA_NJIT — First look for a built-in such as `ewm_mean` or `cum_sum`, then use `@njit`.
Wrong: leave that loop in Python. It takes 0.57 seconds a pass, against 0.01 compiled.
Check: no loop where each step needs the last runs in plain Python.
Why: for one pass over 5 million rows, `ewm_mean` took 0.04 seconds, and Numba 0.33 with its compile. A balance with a floor and a ceiling has no built-in: 0.57 seconds a pass in Python, 0.01 compiled.

REPEATED_STRING_COLUMN_AS_CATEGORICAL — Each row then holds a small integer; a new value that is not listed raises an error.
Wrong: leave the column as `object` strings. Each row holds a pointer to a Python string, and grouping is slow.
Check: no hot string column with few distinct values is stored as `object` or plain strings.
Why: one test cut memory 30 times and grouping time 4 times.

POLARS_SCAN_PARQUET_OR_DUCKDB_BEFORE_CLUSTER — Both read only the needed columns and rows, and spill to disk.
Wrong: reach for a cluster at 100 GB or below. It may be much slower. Published runs show cluster tools many times slower than one large machine.
Check: no cluster tool was added for data that one machine's lazy engine can process.
