# Benchmark spread, environment, and fixed-rate load tests

PUBLISHED_SPEED_FIGURE_TESTED_ON_OWN_WORKLOAD — It takes about an hour before each adoption.
Wrong: migrate on such a figure. Batch code can end up slower than before.
Check: the adoption has your own numbers.
Why: published driver and validation benchmarks disagree by 2 to 12 times.

MIDDLE_VALUE_AND_SPREAD_OF_5_FRESH_PROCESSES — `pyperf` and `hyperfine` start fresh processes for you.
Wrong: trust single runs. They can mislead, because memory layout and hash seeds change with every process. Two runs can then differ by more than the change under test.
Check: each timing comes from at least five fresh process runs and shows its spread.

PYTHON_LIBRARY_VERSIONS_AND_MACHINE_BESIDE_NUMBER — Results differ even by patch release.
Wrong: give a number without its versions. Nobody can repeat it or compare a later one with it.
Check: every reported number names the Python version, the library versions, and the machine.
Why: Python 3.14.5 uses a different garbage collector from 3.14.4.

LOAD_TEST_AT_FIXED_REQUEST_RATE — Use `wrk2` or the k6 `constant-arrival-rate` executor.
Wrong: your client waits for each reply. It stops sending while the server is slow, so the slow period is barely counted.
Check: every load test ran at a fixed request rate and reports the 50th, 95th, and 99th percentile.
Why: one measurement that waited for each reply under-reported the slowest 1% of requests by 200 times.
