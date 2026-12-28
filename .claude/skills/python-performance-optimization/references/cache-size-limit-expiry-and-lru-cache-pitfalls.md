# Cache size limit, expiry, and `lru_cache` pitfalls

CACHE_LAST_WITH_SIZE_LIMIT_AND_EXPIRY — Add one only when the work cannot be removed; each worker process has its own in-process cache.
Wrong: lose a cache with a 90% hit rate. The backend gets ten times the load.
Check: every cache added has a size limit and an expiry time.

LRU_CACHE_ONLY_ON_MODULE_LEVEL_FUNCTION — On a method, `functools.cache` and `functools.lru_cache` hold `self`; pass the needed fields as arguments.
Wrong: cache a method. Every instance stays alive until the cache drops its entry, and memory grows with each object created.
Check: no method carries `functools.cache` or `lru_cache`.
