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
Done when the change is kept or reverted under `GAIN_WITHIN_RUN_SPREAD_REVERTED`, returning to PROFILE until the target is met. If you skip this, a slower change ships under the name of an optimization.

GUARD — Guard the gain with a test or a budget that fails when the gain is lost.
Done when a query-count assertion, an import-time limit, or a benchmark threshold runs in CI. If nothing guards the gain, the next feature brings the cost back and nobody notices.

VALIDATE — Validate the change by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# References

| Situation                                                               | File                                                                   |
| ----------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Adding a cache                                                          | `references/cache-size-limit-expiry-and-lru-cache-pitfalls.md`         |
| The slow path loads or writes rows                                      | `references/bulk-copy-and-related-row-query-counts.md`                 |
| Writing a benchmark, running a load test, or judging a published number | `references/benchmark-spread-environment-and-fixed-rate-load-tests.md` |
| The fix uses asyncio, threads, processes, or a pool                     | `references/asyncio-threads-processes-and-pool-size.md`                |
| Moving a loop to compiled code, or speeding up a command-line tool      | `references/compiled-loops-and-lazy-cli-imports.md`                    |

# Reasoning Principles

WORK_REMOVED_BEFORE_WORK_SPED_UP — A better algorithm, fewer queries, or one batched call can give 100 times or more.
Wrong: tune how the interpreter runs the same steps. That gives a few percent.
Check: each fix says which work it removed, or why none could go.

SYNTAX_TUNED_ONLY_ON_PROFILED_LINE_RUN_MILLIONS_OF_TIMES — A call, an attribute read, and a dict lookup each cost about 20 nanoseconds.
Wrong: rewrite for such gains. Code gets harder to read and no number a user sees moves.
Check: no change rewrites syntax for speed without a profile naming that line.
Why: a comprehension gains about 1.3 times over a loop.

LIMIT_NAMED_CPU_MEMORY_IO_WAIT_OR_QUEUE — Read those figures before choosing a fix, because each has a different cure.
Wrong: use asyncio on CPU-bound code. You gain nothing, and if you add workers to a full database pool, you only lengthen the wait.
Check: the report names one of the four.

ROUND_TRIPS_CUT_BEFORE_PYTHON_TUNED — A round trip goes to the database, the network, or a subprocess.
Wrong: load rows one by one. It is slow.
Check: no loop makes one call per row.
Why: one measured load of 32,500 rows took 129 seconds row by row, against 0.45 seconds as one `COPY`.

EXPLICIT_TIMEOUT_ON_EVERY_OUTBOUND_CALL — `requests` has no default timeout and `aiohttp` waits 300 seconds.
Wrong: set none. One hung upstream holds a worker or a pool slot until the service stops answering.
Check: every HTTP, database, and subprocess call in changed code passes an explicit timeout.

QUEUE_POOL_AND_FAN_OUT_HAVE_MAXIMUM_SIZE — Callers must then wait or reject work when it is full.
Wrong: call `gather` over 10,000 items. 10,000 connections open at once.
Check: every queue, pool, and `gather` in changed code has a stated maximum size.

GAIN_WITHIN_RUN_SPREAD_REVERTED — Compare the gain with the spread between runs of the same benchmark.
Wrong: keep the change anyway. The gain is not real, and the code stays harder to read.
Check: no kept change has a gain smaller than the spread between runs.

# Output Shape

PY_SPY_OR_PROFILING_SAMPLING_NOT_CPROFILE_FOR_TIME — A sampling profiler reads the call stack many times a second; use `cProfile` only for call counts.
Wrong: use `cProfile` for this. It slows the program by about 70% and inflates small functions.
Check: the cost named in PROFILE came from a sampling profiler, in wall-clock mode for code that waits on I/O.
Why: `py-spy` slows a program by about 2%, and Python 3.15 ships `profiling.sampling`. `cProfile` once reported 80% for a function that used 25%.

WALL_CLOCK_PROFILE_FOR_CODE_THAT_WAITS — It includes the waiting; idle threads also show up.
Wrong: profile CPU time. A slow query or a hung call never appears.
Check: the profile of I/O code ran in wall-clock mode.

BENCHMARK_INPUT_AT_PRODUCTION_SIZE — Small inputs hide the costs that grow.
Wrong: use a small fixture. It hides exactly the costs that grow.
Check: the benchmark input matches the size that production sees.
Why: at 100,000 items a list lookup is about 30,000 times slower than a set lookup, and at 100 they cost about the same.

BLOCKING_IO_TO_THREAD_CPU_WORK_TO_PROCESS_POOL — Move both off the event loop; `asyncio.to_thread` does not help CPU work.
Wrong: make a one-second synchronous call on the loop. Every other task is delayed by one second.
Check: no `async def` in changed code calls blocking I/O, `time.sleep`, or long CPU work directly.
Why: the default pool of `to_thread` holds only `min(32, cpus + 4)` threads.

COMMENT_WITH_MEASURED_GAIN_BESIDE_FAST_CODE — Write it wherever speed made the code harder to read.
Wrong: leave it out. They cannot tell a needed trick from an accident, and either remove it or copy it elsewhere.
Check: each piece of code made harder to read for speed carries a comment with its measured gain.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
TARGET_CHECK — Confirm the task states one metric and the value that counts as done.
BASELINE_CHECK — Verify a benchmark script exists and its baseline was recorded before the first change.
MEASURE_CHECK — Confirm every kept change has numbers from before and after on the same input and machine.
REPLACE_LINEAR_STEP_IN_LOOP_CHECK — Confirm no loop in changed code tests `in` on a list, calls `pop(0)` or `insert(0, ...)`, or grows an attribute string with `+=`.
GUARD_CHECK — Verify a test or CI budget fails when the gain is lost.
BUILD_CHECK — Run the project's test suite, and confirm it passes.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
