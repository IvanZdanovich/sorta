---
name: python-functional-programming
description: Use when writing, reviewing, or refactoring Python in a functional style - pure functions, checked immutable records, one type per state, generator pipelines, itertools, functools caching, recursion, and property tests. Not for NumPy, Pandas, or Polars array code; use python-data-oriented-programming.
---

# Intent

Produce Python whose records refuse bad values, whose calculations are pure functions, and whose failures stay visible.
When entries conflict or none applies, choose plain idiomatic Python over a functional pattern borrowed from another language.

# Steps

FLOW: TYPE → SPLIT → COMPUTE → WIRE → VALIDATE

TYPE — Type the data first: one frozen record that checks its own values, and one record type for each state.
Done when no function takes a bare value whose range matters. If you add the checks later, every function that builds a record must change.

SPLIT — Split out side effects by listing each one the code needs before writing it, and giving each a place in the outer layer.
Done when every I/O call, time read, random value, and global state change has its place. If you find them later, they already sit inside the calculations and need a rewrite to move out.

COMPUTE — Compute each result in a function that takes records, including the current time, and returns new ones.
Done when every calculation passes its tests with no `unittest.mock` or `monkeypatch`. A test that needs one shows a side effect still inside the core.

WIRE — Wire the outer layer that reads inputs, calls the core, and then performs the side effects.
Done when effects happen only at the start and end of a request, a job, or a batch. Spread through the flow, they leave no small place to test with real services.

VALIDATE — Validate the code by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# References

| Situation                                                                | File                                                                |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------- |
| Reading a large time-ordered stream, or input nested to an unknown depth | `references/time-ordered-stream-groups-and-deeply-nested-input.md`  |
| Writing tests, or setting up pyright and Ruff                            | `references/hypothesis-properties-pyright-strict-and-ruff-rules.md` |

# Reasoning Principles

RECORD_VALIDATES_RANGE_AND_TYPE_IN_POST_INIT — Check in `__post_init__`, not only in the loader; type hints and `NewType` check nothing at run time.
Wrong: check only in the loader. `Parcel(weight_grams=-5)` in another module is accepted.
Check: building each record directly with a value outside its range, and with a wrong type, raises an error.
Why: `replace` runs the check again. Refuse the wrong type too, because `5.5` and `True` pass a range test.

ONE_FROZEN_RECORD_TYPE_PER_STATE_TRANSITION_TAKES_ITS_START — Pyright then reports a wrong move before the code runs.
Wrong: keep one record with a `status` field. Every transition must test it at run time, and testing the field does not narrow the record.
Check: no transition accepts a state it must refuse, and no `replace` call changes a state.
Why: build the next state with its constructor, because pyright 1.1 does not check the values given to `replace`.

MATCH_ON_OWN_UNION_ENDS_WITH_ASSERT_NEVER — Write `case _: assert_never(value)`; pyright then reports every `match` that misses a new state.
Wrong: write `case _:` with a real answer. The new state silently takes that answer. At run time `assert_never` raises, so an unchecked project still sees the gap.
Check: every `match` over an own union lists each member and ends with `assert_never`.

# Output Shape

FROZEN_SLOTS_DATACLASS_STATES_AND_TRANSITION — The check sits in the record, and `sell_ticket` cannot take a sold ticket, as below.
Wrong: leave out the type test. `Seat(True)` is a valid seat.
Check: new records follow the shape.

```python
from dataclasses import dataclass
from typing import assert_never


@dataclass(frozen=True, slots=True)
class Seat:
    number: int

    def __post_init__(self) -> None:
        if type(self.number) is not int or not 1 <= self.number <= 400:
            raise ValueError(f"seat must be a whole number from 1 to 400, got {self.number!r}")


@dataclass(frozen=True, slots=True)
class HeldTicket:
    seat: Seat


@dataclass(frozen=True, slots=True)
class SoldTicket:
    seat: Seat
    receipt: str


type Ticket = HeldTicket | SoldTicket


def sell_ticket(ticket: HeldTicket, receipt: str) -> SoldTicket:
    return SoldTicket(ticket.seat, receipt)


def describe_ticket(ticket: Ticket) -> str:
    match ticket:
        case HeldTicket():
            return f"seat {ticket.seat.number} is held"
        case SoldTicket():
            return f"seat {ticket.seat.number} is sold, receipt {ticket.receipt}"
        case _:
            assert_never(ticket)
```

PUBLIC_FUNCTION_NAMED_ACTION_AND_SUBJECT_UNIQUE_IN_PROJECT — Write `get_customer` or `take_stock`; keep private helpers and names that a library fixes.
Wrong: write `get`, `load`, or `validate`. The same name lands in every module, and a search finds all of them.
Check: each new public function and method has a name that holds an action and a subject and is defined once in the project.
Why: the subject is repeated in `customers.get_customer()`, which is fine.

FUNCTION_NAME_SAYS_NETWORK_CALL_OR_MESSAGE — Write `fetch_credit_score` or `mark_order_paid_and_email_receipt`; a long name often shows that the function should be two.
Wrong: write `credit_score`. It reads like a stored value, and someone calls it in a loop. If you write `mark_paid`, a script that repairs old orders mails every customer.
Check: the public function around each HTTP, mail, and queue call names it.

GET_RAISES_ON_MISS_FIND_RETURNS_NONE — The caller then knows from the name whether to handle a missing record.
Wrong: write `find_by_id` for one that raises. Next to `find_by_email` that returns nothing, the caller checks for a value that never comes and misses the error.
Check: no `get` lookup returns `None` for a missing record, and no `find` lookup raises for one.

ONCE_ONLY_SETUP_UNDER_THREADING_LOCK_NOT_CACHE — Use a `threading.Lock`; neither `functools.cache` nor `cached_property` holds a lock during the call.
Wrong: rely on them. Two threads can both run the body, so a connection or file opens twice.
Check: no setup that must run once in threaded code relies on `cache` or `cached_property` without a lock.
Why: `cached_property` lost its lock in Python 3.12.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
PURITY_CHECK — Confirm no core function performs I/O, changes object attributes, or reads `time.time()`, `datetime.now()`, `random`, or `os.environ`.
MOCK_CHECK — Confirm no core test uses `unittest.mock`, `monkeypatch`, or another stub.
ARGUMENT_CHECK — Verify no function calls `.sort()`, `.append()`, `.update()`, or `.pop()`, or assigns an item or attribute, on a value it received as an argument.
BUILD_CHECK — Run the project's test suite, and confirm it passes.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
