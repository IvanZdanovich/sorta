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

# Reasoning Principles

CHECK_VALUES_WHEN_BUILT — Check each range and format in the record's `__post_init__`, not only in the function that loads it.
Python type hints and `NewType` check nothing at run time. If you check only in the loader, `Parcel(weight_grams=-5)` in another module is accepted: seven agents of seven left this open. `replace` runs the check again. Refuse the wrong type too, because `5.5` and `True` pass a range test. The cost is a second check on loaded data.

GIVE_STATES_OWN_RECORDS — Give each state its own record type, and let each transition take only the state it starts from.
Pyright then reports a wrong move before the code runs. If you keep one record with a `status` field, every transition must test it at run time, and testing the field does not narrow the record. Build the next state with its constructor, because pyright 1.1 does not check the values given to `replace`. The cost is shared fields repeated or held in one inner record.

END_MATCH_WITH_ASSERT_NEVER — End each `match` over your own union with `case _: assert_never(value)`.
Pyright then reports every `match` that misses a state you add later. If you write `case _:` with a real answer, the new state silently takes that answer. At run time `assert_never` raises, so an unchecked project still sees the gap. The cost is two lines in each `match`.

WALK_NESTED_INPUT_WITH_STACK — Walk nested input with a list as a stack, rather than with a function that calls itself.
CPython raises `RecursionError` at 1,000 frames by default. If you recurse over a partner's folders or replies, one deep file stops the whole job. If you invent a depth limit instead, you refuse input that is valid, so set one only where the format states it. `json.loads` also raises at a great depth, so catch it where you catch bad JSON. The cost is a loop that reads less clearly than the recursion.

CLOSE_IDLE_GROUPS — Close each open group of a time-ordered stream as soon as time has passed its limit, not when its key returns.
A stream over a large file must forget what is finished. If you keep one open entry per client until that client comes back, memory grows with every client that never does. One agent run of four did this. An `OrderedDict` ordered by last use finds the idle ones first. The cost is groups that come out in order of their end.

TEST_RULES_WITH_PROPERTIES — Test each rule that holds for every input with a Hypothesis property, beside the exact examples.
Good rules are a round trip, a total that never falls below zero, and a bad value that is always refused. If you write only examples, you test the cases you thought of: seven agents of seven did. In a study of 40 projects, one property found about 50 times as many seeded bugs as one unit test. The cost is a test dependency.

# Output Shape

SHAPE_RECORDS_LIKE_THIS — Shape checked values, states, and transitions like this example.
The check sits in the record, and `sell_ticket` cannot take a sold ticket. If you leave out the type test, `Seat(True)` is a valid seat.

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

NAME_ACTION_AND_SUBJECT — Name each public function and method with its action and its subject, such as `get_customer` or `take_stock`, and use the name for one thing in the project.
A search for `get_customer` then finds its callers and nothing else. If you write `get`, `load`, or `validate`, the same name lands in every module: five agents of five did this in small three-module projects. Keep names that a library or shared interface fixes, and private helpers. The cost is a repeated word in `customers.get_customer()`.

NAME_OUTSIDE_EFFECT — Name the network call or the message a function sends, such as `fetch_credit_score` or `mark_order_paid_and_email_receipt`.
A caller then expects a wait, a failure, or a mail that cannot be taken back. If you write `credit_score`, it reads like a stored value, and someone calls it in a loop. If you write `mark_paid`, a script that repairs old orders mails every customer. The cost is a long name, which often shows that the function should be two.

START_LOOKUP_BY_OUTCOME — Start a lookup with `get` when a missing record is an error, and with `find` when it may return `None`.
The caller then knows from the name whether to handle a missing record. If you write `find_by_id` for one that raises, next to `find_by_email` that returns nothing, the caller checks for a value that never comes and misses the error. The cost is a rename when a lookup changes its answer.

GUARD_ONCE_ONLY_SETUP — Guard setup that must run exactly once with an explicit `threading.Lock`, rather than relying on `functools.cache` or `cached_property`.
Neither `functools.cache` nor `cached_property` holds a lock during the call, and `cached_property` lost its lock in Python 3.12. If you rely on them, two threads can both run the body, so a connection or file opens twice. The cost is a lock to write and to keep free of deadlock.

TURN_ON_QUIET_CHECKS — Turn on pyright's strict mode, and Ruff's `ASYNC`, `B`, `BLE`, `C417`, `DTZ`, and `S101` rules, with `S101` off for tests.
Strict mode reports a `match` that misses a state, and `S101` an `assert` used as a check, which `python -O` removes. If you keep Ruff's defaults, they report 1 of 16 seeded mistakes in plain code, against 3 with these rules. The cost is type hints on every function.

# Validation

CHECK_VALUES_WHEN_BUILT_CHECK — Verify building each record directly with a value outside its range, and with a wrong type, raises an error.
GIVE_STATES_OWN_RECORDS_CHECK — Confirm no transition accepts a state it must refuse, and no `replace` call changes a state.
END_MATCH_WITH_ASSERT_NEVER_CHECK — Verify every `match` over an own union lists each member and ends with `assert_never`.
PURITY_CHECK — Confirm no core function performs I/O, changes object attributes, or reads `time.time()`, `datetime.now()`, `random`, or `os.environ`.
MOCK_CHECK — Confirm no core test uses `unittest.mock`, `monkeypatch`, or another stub.
ARGUMENT_CHECK — Verify no function calls `.sort()`, `.append()`, `.update()`, or `.pop()`, or assigns an item or attribute, on a value it received as an argument.
WALK_NESTED_INPUT_WITH_STACK_CHECK — Run nested input of 5,000 levels, and confirm it gives the right result.
CLOSE_IDLE_GROUPS_CHECK — Confirm no stage over a long stream keeps an entry for a key that is finished.
TEST_RULES_WITH_PROPERTIES_CHECK — Confirm each checked record and each total has a Hypothesis property.
NAME_ACTION_AND_SUBJECT_CHECK — Confirm each new public function and method has a name that holds an action and a subject and is defined once in the project.
NAME_OUTSIDE_EFFECT_CHECK — Confirm the public function around each HTTP, mail, and queue call names it.
START_LOOKUP_BY_OUTCOME_CHECK — Confirm no `get` lookup returns `None` for a missing record, and no `find` lookup raises for one.
GUARD_ONCE_ONLY_SETUP_CHECK — Confirm no setup that must run once in threaded code relies on `cache` or `cached_property` without a lock.
TURN_ON_QUIET_CHECKS_CHECK — Run pyright and Ruff with the settings above, and confirm both report nothing.
BUILD_CHECK — Run the project's test suite, and confirm it passes.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
