---
name: python-functional-programming
description: Use when writing, reviewing, or refactoring Python in a functional style - pure functions, immutable records, comprehensions, generator pipelines, itertools, functools caching, and error handling in batch pipelines. Not for NumPy, Pandas, or Polars array code; use python-data-oriented-programming.
---

# Intent

Produce Python whose calculations are pure module-level functions over immutable records, with every failure kept visible.
When entries conflict or none applies, choose plain idiomatic Python over a functional pattern borrowed from another language.

# Steps

FLOW: SPLIT → COMPUTE → WIRE → [PROFILE] → VALIDATE

SPLIT — Split out side effects by listing each one the code needs before writing it, and giving each a place in the outer layer.
Done when every I/O call, time read, random value, global state change, and attribute change has its place. If you find them later, they already sit inside the calculations and need a rewrite to move out.

COMPUTE — Compute each result in a function that takes immutable records and returns new ones, tested without mocks.
Done when every calculation passes its tests with no `unittest.mock` or `monkeypatch`. A test that needs one shows a side effect still inside the core.

WIRE — Wire the outer layer that reads inputs, calls the core, and then performs the side effects.
Done when effects happen only at the start and end of a request or job. Spread through the flow, they leave no small place to test with real services.

PROFILE — Profile a change made for speed by measuring time and memory before and after it.
Done when `timeit`, `py-spy`, or `tracemalloc` numbers exist for both versions on input of production size, and the better one is kept. A rewrite based on a guess about speed often changes nothing and costs readability.

VALIDATE — Validate the code by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# Reasoning Principles

KEEP_CALCULATIONS_PURE — Keep calculations in module-level pure functions, and do I/O, database calls, and object state changes only in the outer layer.
A pure function is tested by its result. If you mix a counter update into a calculation in a class method, you can test it only through the object. If you mix in I/O, tests need mocks, which check calls instead of results. The cost is an outer layer that must gather every input before the call.

PASS_TIME_AND_RANDOM_IN — Pass the current time, random values, and settings into a calculation as arguments.
A function that calls `time.time()`, `random.random()`, or reads `os.environ` is not pure, even with no I/O. If you keep such calls inside, tests pass or fail by the day or the machine, and caching returns old results. The cost is longer argument lists.

CHANGE_LOCAL_VALUES_IN_PLACE — Change a list or dict in place freely when the same function created it and has not returned it yet.
Purity is about what callers can see. If you copy a private value on every step, you add work and memory, and protect no one. The cost is a bug the day the value is returned or shared without a copy.

WRITE_DEEP_RECURSION_AS_LOOP — Write recursion that can go deeper than 500 calls as a loop, or with a list used as an explicit stack.
CPython never reuses the stack frame for a call in last position, which other languages call tail call optimization. If you recurse too deep, it raises `RecursionError` at the default limit of 1,000 frames. The cost is a loop that reads less clearly than the recursion it replaces.

RAISE_SPECIFIC_EXCEPTIONS — Raise a specific exception for input the code cannot handle, rather than wrapping values in `Maybe`, `Either`, or `Result` classes.
Python readers expect `try` and `except`. If you use wrapper classes, they hide the real error behind `bind` calls, make tracebacks harder to read, and fight with every library that raises. The cost is that type hints do not show which errors a function can raise.

RETURN_BATCH_ERRORS_AS_RECORDS — Return a record holding the raw input and the error message for each failed item when one bad item must not stop a batch.
An error record keeps the failure and its cause together. If you catch the error and return a default such as `0`, the failure looks like a valid result. The bad value then spreads into later stages with no trace of its cause. The cost is that every later stage must handle two kinds of record.

# Output Shape

NAME_ACTION_AND_SUBJECT — Name each public function and method with its action and its subject, such as `get_customer` or `take_stock`, and use the name for one thing in the project.
A search for `get_customer` then finds its callers and nothing else. If you write `get`, `load`, or `validate`, the same name lands in every module: five agents of five did this in small three-module projects. Keep names that a library or shared interface fixes, and private helpers. The cost is a repeated word in `customers.get_customer()`.

NAME_OUTSIDE_EFFECT — Name the network call or the message a function sends, such as `fetch_credit_score` or `mark_order_paid_and_email_receipt`.
A caller then expects a wait, a failure, or a mail that cannot be taken back. If you write `credit_score`, it reads like a stored value, and someone calls it in a loop. If you write `mark_paid`, a script that repairs old orders mails every customer. The cost is a long name, which often shows that the function should be two.

START_LOOKUP_BY_OUTCOME — Start a lookup with `get` when a missing record is an error, and with `find` when it may return `None`.
The caller then knows from the name whether to handle a missing record. If you write `find_by_id` for one that raises, next to `find_by_email` that returns nothing, the caller checks for a value that never comes and misses the error. The cost is a rename when a lookup changes its answer.

PASS_DEEPLY_FROZEN_RECORDS — Pass records between stages as `@dataclass(frozen=True)` or `NamedTuple`, with only immutable field types such as `tuple` and `frozenset`.
`frozen=True` and `tuple` lock only the top level. If you keep a `list` field, it still changes in place. If you pass plain dicts between stages, they break silently when one stage renames a key. The cost is conversion at the edges, where libraries hand over lists and dicts.

CHAIN_LAZY_STAGES — Chain stages with generator expressions and `itertools` when the input can exceed 100,000 items, and call `list()` only on the final result.
A lazy chain does not hold the whole input between stages. If you call `list()` between stages, each call loads the whole input into memory again, and large inputs crash the process. The cost is that a generator can be read only once, and its errors appear far from their cause.

HAND_WORK_THROUGH_QUEUE — Hand items to worker threads through `queue.Queue`, rather than letting several threads read one generator.
A `queue.Queue` is made to hand items between threads. If two threads call `next()` on one generator, it raises `ValueError: generator already executing`. Other iterators may skip or repeat items with no error. The cost is more code than a shared generator.

GUARD_ONCE_ONLY_SETUP — Guard setup that must run exactly once with an explicit `threading.Lock`, rather than relying on `functools.cache` or `cached_property`.
Neither `functools.cache` nor `cached_property` holds a lock during the call, and `cached_property` lost its lock in Python 3.12. If you rely on them, two threads can both run the body, so a connection or file opens twice. The cost is a lock to write and to keep free of deadlock.

# Validation

PURITY_CHECK — Confirm no core function performs I/O, changes object attributes, or reads `time.time()`, `datetime.now()`, `random`, or `os.environ`.
MOCK_CHECK — Confirm no core test uses `unittest.mock`, `monkeypatch`, or another stub.
ARGUMENT_CHECK — Verify no function calls `.sort()`, `.append()`, `.update()`, or `.pop()`, or assigns an item or attribute, on a value it received as an argument.
RECURSION_CHECK — Confirm no recursive function can go deeper than 500 calls on real input.
WRAPPER_CHECK — Confirm the code defines no `Maybe`, `Either`, or `Result` wrapper class with `bind` or `map` methods.
BATCH_ERROR_CHECK — Verify every `except` inside a batch stage keeps the raw input and the error message, rather than returning a default value.
RECORD_CHECK — Verify every record passed between stages is a frozen dataclass or `NamedTuple` with no `list`, `dict`, or `set` field.
LAZY_CHECK — Confirm no pipeline over input that can exceed 100,000 items calls `list()` or `tuple()` between stages.
INFINITE_CHECK — Confirm every `count`, `cycle`, or `repeat` is cut by `islice` or `takewhile` before it is read to the end.
GROUPBY_CHECK — Verify every `itertools.groupby` call reads input sorted by the same key.
TEE_CHECK — Confirm no `tee` copy is read to the end while another copy waits.
THREAD_CHECK — Confirm no generator or iterator is read by more than one thread.
CACHE_CHECK — Verify every `cache` or `lru_cache` function reads nothing but its arguments.
GUARD_ONCE_ONLY_SETUP_CHECK — Confirm no setup that must run once in threaded code relies on `cache` or `cached_property` without a lock.
PROFILE_CHECK — Confirm every change made for speed has measurements from before and after it, taken on input of production size.
NAME_ACTION_AND_SUBJECT_CHECK — Confirm each new public function and method has a name that holds an action and a subject and is defined once in the project.
NAME_OUTSIDE_EFFECT_CHECK — Confirm the public function around each HTTP, mail, and queue call names it.
START_LOOKUP_BY_OUTCOME_CHECK — Confirm no `get` lookup returns `None` for a missing record, and no `find` lookup raises for one.
LINT_CHECK — Run Ruff with rules `B019`, `B023`, `B031`, `C417`, `BLE001`, `E731`, and `ASYNC` enabled, and confirm it reports nothing.
BUILD_CHECK — Run the project's test suite, and confirm it passes.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
