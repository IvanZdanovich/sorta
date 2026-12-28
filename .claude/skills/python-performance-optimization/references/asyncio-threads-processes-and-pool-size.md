# asyncio, threads, processes, and pool size

ASYNCIO_OR_THREADS_FOR_WAITS_PROCESSES_FOR_CPU — Processes copy data between them, and use about 16 MB each when empty.
Wrong: use asyncio for CPU work. No task runs faster, and all of them wait.
Check: the choice matches the named limit.
Why: asyncio holds more waits per core but makes no single request faster, and its gain disappears when the downstream pool is the limit.

HOT_PATH_IN_ONE_PROCESS_NOT_ACROSS_SERVICES — A function call costs about 20 nanoseconds.
Wrong: split the path across services. A network call adds encoding, a wait, and retries that multiply load on the layer below.
Check: no network hop was added to the hot path.

POOL_SIZE_FROM_CONTAINER_CPU_LIMIT_NOT_OS_CPU_COUNT — Set `PYTHON_CPU_COUNT` on Python 3.13 or later, or pass the limit as a setting.
Wrong: use `os.cpu_count()`. It returns the host's cores: a half-core container on a 20-core host starts 20 workers. They spend the CPU allowance early and then stall.
Check: no pool size in container code comes from `os.cpu_count()` alone.

CREATED_TASK_REFERENCED_OR_IN_TASKGROUP — `asyncio.TaskGroup` also cancels the other tasks when one fails, where `gather` leaves them running.
Wrong: hold no reference. The task can be garbage collected before it finishes, because the event loop keeps only weak references.
Check: every `create_task` result is stored or created inside a `TaskGroup`.

PROCESS_MAP_CHUNKSIZE_FOR_SMALL_ITEMS — Pass `chunksize` to `ProcessPoolExecutor.map`, so that one hand-off sends several items.
Wrong: keep the default of 1. Every item travels to a worker and back alone, and that hand-off outweighs the work itself.
Check: the pool run is faster than the plain loop.
