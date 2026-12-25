---
name: python-performance-optimization
description: Use when making Python code faster or lighter, or reviewing a change made for speed - profiling a slow CLI, API, worker, or pipeline, choosing batching, caching, asyncio, threads, processes, or native code, and proving the gain. Not for slow HTTP endpoints under load; use backend-api-performance.
---

# Intent

Produce a Python change that is measurably faster or lighter, proven by numbers from before and after on the same input.
When entries conflict or none applies, choose correct, simple code over a faster version that is harder to read.

# Steps

FLOW: TARGET → REPRODUCE → PROFILE → CHANGE → MEASURE ↺ PROFILE → GUARD → VALIDATE

TARGET — Target one metric with a value that counts as done.
Done when the task names one of latency, throughput, start time, or peak memory, and a threshold for it. Without a threshold the tuning never ends, and effort goes to a metric no user asked about.

REPRODUCE — Reproduce the slow case in a benchmark script that runs with no manual step.
Done when the script prints a baseline for the target metric. Without a baseline, no later number can show a gain.

PROFILE — Profile the benchmark and name the single largest cost.
Done when one function, query, or wait is named with its share of the total. A fix chosen by guess usually lands on code that was never slow.

CHANGE — Change one thing aimed at the named cost.
Done when that one change is in and the test suite still passes. Two changes made together cannot be told apart in the next measurement.

MEASURE — Measure the same benchmark again and compare it with the baseline.
Done when the change is kept or reverted under `REVERT_GAIN_WITHIN_NOISE`, returning to PROFILE until the target is met. If you skip this, a slower change ships under the name of an optimization.

GUARD — Guard the gain with a test or a budget that fails when the gain is lost.
Done when a query-count assertion, an import-time limit, or a benchmark threshold runs in CI. If nothing guards the gain, the next feature brings the cost back and nobody notices.

VALIDATE — Validate the change by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# Reasoning Principles

REMOVE_WORK_BEFORE_SPEEDING_IT — Remove work before making the same work run faster.
A better algorithm, fewer queries, or one batched call gives gains of 100 times or more. Tuning how the interpreter runs the same steps gives a few percent. The cost is a larger change, since removing work reshapes a loop or a query instead of one line.

LEAVE_SYNTAX_TUNING_ALONE — Leave syntax-level tuning alone unless a profile shows the line running millions of times.
On current CPython a call, an attribute read, and a dict lookup each cost about 20 nanoseconds. A comprehension gains about 1.3 times over a loop. If you rewrite for such gains, code gets harder to read and no number a user sees moves. The cost is a small loss inside a truly hot loop.

NAME_LIMITING_RESOURCE — Name the one resource that limits the workload before choosing a fix: CPU, memory, waiting on I/O, or a queue.
Each has a different cure. If you use asyncio on CPU-bound code, you gain nothing, and if you add workers to a full database pool, you only lengthen the wait. The cost is a few minutes spent reading CPU, memory, and wait figures first.

CUT_ROUND_TRIPS_FIRST — Cut round trips to the database, the network, and subprocesses before tuning the Python around them.
A single local database call costs as much as thousands of function calls. If you load rows one by one, it is slow: one measured load of 32,500 rows took 129 seconds, against 0.45 seconds as one `COPY`. The cost is harder error handling, since one bad row can now fail the whole batch.

CHOOSE_CONCURRENCY_BY_WAITING — Choose asyncio or threads for many slow waits, and processes for CPU work written in Python.
Asyncio holds more waits per core but makes no single request faster, and its gain disappears when the downstream pool is the limit. Processes run Python in parallel, but they copy data between them and use about 16 MB each when empty. The cost is a second model to operate when a service has both kinds of work.

SET_TIMEOUT_ON_EVERY_CALL — Set an explicit timeout on every outbound call.
`requests` has no default timeout and `aiohttp` waits 300 seconds. If you set none, one hung upstream holds a worker or a pool slot until the service stops answering. The cost is a new error path to handle and a value to choose for each dependency.

LIMIT_QUEUES_AND_FAN_OUT — Limit the size of every queue, pool, and fan-out.
A limit keeps load inside what the process can hold. If you `gather` over 10,000 items without one, 10,000 connections open at once, and an unbounded queue hides overload until memory runs out. The cost is that callers must handle a full queue by waiting or by rejecting work.

ADD_CACHE_LAST — Add a cache only when the work cannot be removed, and give it a size limit and an expiry time.
A cache serves old data and hides how weak the backend is, and under several worker processes each worker has its own in-process cache. If you lose a cache with a 90% hit rate, the backend gets ten times the load. The cost is repeated work that a cache would have saved.

USE_COMPILED_LIBRARY_FIRST — Use an existing compiled library before writing a native extension of your own.
`orjson`, NumPy, Polars, and DuckDB already move whole loops into native code and ship ready-built packages. If you write your own Rust or C extension, you add a second language and a build for every Python version and platform. The cost is one more dependency, and speed figures from its authors that still need testing.

MOVE_WHOLE_LOOP_ACROSS — Move the whole loop into native code rather than calling a native function once per item.
Each crossing between Python and native code has its own price. If you call a native function a million times from a Python loop, it loses most of its gain. The cost is that the data must be laid out as arrays or bytes before the call.

KEEP_HOT_PATH_IN_PROCESS — Keep a hot path inside one process rather than splitting it across services.
A function call costs about 20 nanoseconds. If you split the path across services, a network call adds encoding, a wait, and retries that multiply load on the layer below. The cost is giving up separate deploys and failure isolation for that path.

TEST_VENDOR_NUMBERS_YOURSELF — Test a speed figure published by a library's own authors on your own workload before acting on it.
Published driver and validation benchmarks disagree by 2 to 12 times, and others could not repeat several of them. If you migrate on such a figure, batch code can end up slower than before. The cost is about an hour of benchmarking before each adoption.

REVERT_GAIN_WITHIN_NOISE — Revert a change whose gain is smaller than the spread between runs of the same benchmark.
Such a gain is not real. If you keep the change, the code keeps the extra complexity anyway. The cost is losing a few true small gains that the benchmark cannot see.

# Output Shape

USE_SAMPLING_PROFILER — Use a sampling profiler, which reads the call stack many times a second, rather than `cProfile` to find where time goes.
`py-spy` slows a program by about 2%, and Python 3.15 ships `profiling.sampling`. If you use `cProfile` for this, it slows the program by about 70% and inflates small functions. One study saw it report 80% for a function that used 25%. The cost is no exact call counts, so use `cProfile` when counts are the question.

PROFILE_WALL_TIME_FOR_WAITS — Profile wall-clock time rather than CPU time for code that waits on I/O.
Wall-clock time includes the waiting. If you profile CPU time, a slow query or a hung call never appears. The cost is idle threads showing up in the result.

BENCHMARK_AT_PRODUCTION_SIZE — Benchmark on input of the size that production sees.
At 100 items a list lookup and a set lookup cost about the same, but at 100,000 items the list is about 30,000 times slower. If you use a small fixture, it hides exactly the costs that grow. The cost is slower benchmark runs and test data to build.

REPORT_MIDDLE_AND_SPREAD — Report each timing as a middle value and its spread over at least five fresh process runs.
`pyperf` and `hyperfine` start fresh processes for you. If you trust single runs, they can mislead, because memory layout and hash seeds change with every process. Two runs can then differ by more than the change under test. The cost is longer benchmark runs.

STATE_VERSIONS_WITH_NUMBERS — State the Python version, the library versions, and the machine beside every number.
Results differ even by patch release: Python 3.14.5 uses a different garbage collector from 3.14.4. If you give a number without its versions, nobody can repeat it or compare a later one with it.

DRIVE_LOAD_AT_FIXED_RATE — Drive a load test at a fixed request rate rather than sending each request after the previous reply.
`wrk2` and the k6 `constant-arrival-rate` executor hold a fixed rate. If your client waits for each reply, it stops sending while the server is slow, so the slow period is barely counted. One measurement under-reported the slowest 1% of requests by 200 times. The cost is a rate to choose beforehand.

BATCH_ROWS_IN_ONE_STATEMENT — Batch rows into one multi-row statement or `COPY` rather than trusting `executemany` to batch them.
Count the statements the driver really sends. If you trust `executemany` in `psycopg2`, it sends one statement per row and gains nothing, while `execute_values` ran about 85 times faster. The cost is memory for the batch, and a harder search for the one bad row.

ASSERT_QUERY_COUNT_IN_TESTS — Assert the number of queries in a test for each code path that loads related rows.
Django has `assertNumQueries`, and SQLAlchemy `lazy="raise"` turns the extra query into an error. If you rely on reading the code, you can miss lazy loading: it sends one query per parent row, yet reads like one query. The cost is a test to update whenever the queries change on purpose.

SIZE_POOLS_FROM_CPU_LIMIT — Size worker and thread pools from the container's CPU limit rather than from `os.cpu_count()`.
Set `PYTHON_CPU_COUNT` on Python 3.13 or later, or pass the limit as a setting. If you use `os.cpu_count()`, it returns the host's cores: a half-core container on a 20-core host starts 20 workers. They spend the CPU allowance early and then stall. The cost is one more value to configure per deployment.

RUN_BLOCKING_CALLS_OFF_LOOP — Run blocking calls off the event loop, in `asyncio.to_thread` for I/O and in a process pool for CPU work.
`to_thread` does not help CPU work, and its default pool holds only `min(32, cpus + 4)` threads. If you make a one-second synchronous call on the loop, every other task is delayed by one second. The cost is hand-off time on each call.

HOLD_REFERENCE_TO_EVERY_TASK — Hold a reference to every task created, or create tasks inside `asyncio.TaskGroup`.
`TaskGroup` also cancels the other tasks when one fails, where `gather` leaves them running. If you hold no reference, the task can be garbage collected before it finishes, because the event loop keeps only weak references. The cost is a set or a group to manage.

PASS_CHUNKSIZE_TO_PROCESS_MAP — Pass a `chunksize` to `ProcessPoolExecutor.map` when the items are small.
A larger chunk sends several items in one hand-off. If you keep the default of 1, every item travels to a worker and back alone, and that hand-off outweighs the work itself. The cost is uneven load when a few items are much slower than the rest.

DEFER_HEAVY_IMPORTS_IN_CLI — Defer a heavy import in a command-line tool to the command that uses it, after measuring with `python -X importtime`.
Every start pays for every top-level import, and one tool's `--help` fell from 104 ms to 36 ms this way. If you defer imports in a long-running service, a missing module no longer fails at start. The cost is an import error that appears only when the command runs.

KEEP_LRU_CACHE_OFF_METHODS — Keep `functools.lru_cache` and `functools.cache` on module-level functions rather than on methods.
On a method the cache holds `self`. If you cache a method, every instance stays alive until the cache drops its entry, and memory grows with each object created. The cost is passing the needed fields as arguments.

STATE_GAIN_BESIDE_FAST_CODE — State the measured gain in a comment beside any code made harder to read for speed.
The comment tells the next reader why the code is unusual. If you leave it out, they cannot tell a needed trick from an accident, and either remove it or copy it elsewhere. The cost is a comment that goes stale when the code around it changes.

# Validation

TARGET_CHECK — Confirm the task states one metric and the value that counts as done.
BASELINE_CHECK — Verify a benchmark script exists and its baseline was recorded before the first change.
MEASURE_CHECK — Confirm every kept change has numbers from before and after on the same input and machine.
REVERT_GAIN_WITHIN_NOISE_CHECK — Confirm no kept change has a gain smaller than the spread between runs.
USE_SAMPLING_PROFILER_CHECK — Confirm the cost named in PROFILE came from a sampling profiler, in wall-clock mode for code that waits on I/O.
BENCHMARK_AT_PRODUCTION_SIZE_CHECK — Verify the benchmark input matches the size that production sees.
REPORT_MIDDLE_AND_SPREAD_CHECK — Verify each timing comes from at least five fresh process runs and shows its spread.
STATE_VERSIONS_WITH_NUMBERS_CHECK — Verify every reported number names the Python version, the library versions, and the machine.
DRIVE_LOAD_AT_FIXED_RATE_CHECK — Confirm every load test ran at a fixed request rate and reports the 50th, 95th, and 99th percentile.
LEAVE_SYNTAX_TUNING_ALONE_CHECK — Confirm no change rewrites syntax for speed without a profile naming that line.
REPLACE_LINEAR_STEP_IN_LOOP_CHECK — Confirm no loop in changed code tests `in` on a list, calls `pop(0)` or `insert(0, ...)`, or grows an attribute string with `+=`.
SET_TIMEOUT_ON_EVERY_CALL_CHECK — Verify every HTTP, database, and subprocess call in changed code passes an explicit timeout.
LIMIT_QUEUES_AND_FAN_OUT_CHECK — Verify every queue, pool, and `gather` in changed code has a stated maximum size.
ADD_CACHE_LAST_CHECK — Verify every cache added has a size limit and an expiry time.
KEEP_LRU_CACHE_OFF_METHODS_CHECK — Confirm no method carries `functools.cache` or `lru_cache`.
ASSERT_QUERY_COUNT_IN_TESTS_CHECK — Verify each changed code path that loads related rows has a test asserting its query count.
RUN_BLOCKING_CALLS_OFF_LOOP_CHECK — Confirm no `async def` in changed code calls blocking I/O, `time.sleep`, or long CPU work directly.
HOLD_REFERENCE_TO_EVERY_TASK_CHECK — Confirm every `create_task` result is stored or created inside a `TaskGroup`.
SIZE_POOLS_FROM_CPU_LIMIT_CHECK — Confirm no pool size in container code comes from `os.cpu_count()` alone.
STATE_GAIN_BESIDE_FAST_CODE_CHECK — Verify each piece of code made harder to read for speed carries a comment with its measured gain.
GUARD_CHECK — Verify a test or CI budget fails when the gain is lost.
BUILD_CHECK — Run the project's test suite, and confirm it passes.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
