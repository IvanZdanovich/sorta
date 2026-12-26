---
paths:
  - '**/test_*.py'
  - '**/*_test.py'
  - '**/conftest.py'
---

# Intent

Produce pytest tests that fail when the code under test is wrong.
When entries conflict or none applies, choose the assertion that reads more of the result.

# Reasoning Principles

LEAVE_UNIT_UNPATCHED — Leave the function under test and its private helpers unpatched.
A test of the public API still runs the real helpers. If you patch them, faults hide: on a seeded order service, patching the rounding helper hid a rounding fault from every test. The cost is test setup through the public API.

BUILD_MOCKS_WITH_SPEC — Build every mock with `create_autospec(Port, instance=True)` or `spec=`, never as a bare `Mock()`.
A specced mock raises on unknown attributes and wrong signatures. If you use a bare Mock, it accepts any attribute, so a mistyped method name passes unless the test asserts that exact call. The cost is a real class or protocol to spec against.

PATCH_WHERE_LOOKED_UP — Patch a name as `patch("<caller_module>.<name>")` in the module that looks it up, not in the module that defines it.
`from mail import send` copies the name into the caller. If you then patch `mail.send`, the caller's copy stays live, and the real call still runs. The cost is knowing how the caller imports the name.

ASSERT_STATE_OVER_CALLS — Assert on returned values and fake state rather than on call order with `assert_has_calls` or `call_args_list`.
Call-order assertions tie a test to the implementation sequence. If you assert on call order, the test can pass by luck. One such test survived a reordered loop only because its data was already sorted. The cost is state that must be visible, often through a fake.

FIX_OR_DELETE_SKIPPED — Fix or delete a skipped test instead of leaving `skip` or a non-strict `xfail` in place.
A skipped, empty-parametrized, or expected-to-fail test reports neither pass nor fail. If you leave it, it never gates a change. A skip with a declared-spec mark that a report lists and counts, such as `@declared(reason)`, is exempt: it records an agreed requirement not yet automated. The cost is deciding now what the test should check.

ENABLE_RUFF_TEST_RULES — Enable ruff's `PT` family with `F631`, `S110`, and `BLE001` for test files.
PT012 catches asserts after the raising call inside `pytest.raises`. F631 catches an assert on a tuple, which is always true. S110 and BLE001 catch a broad `except` that swallows an assert. If you rely on pytest alone, tests that cannot fail still pass. On eleven such tests, these rules caught three patterns that pytest passed. The cost is some PT style rules to ignore.

# Output Shape

COMPARE_WHOLE_RESULT — Compare the whole returned object with `assert result == expected` rather than one field of it.
A whole-object comparison reads every field. If you compare one field, faults in the others pass: seeded faults that set a returned order's lines to `None` survived the strongest suite. The cost is a longer expected value.

CHECK_EXCEPTION_DETAILS — Check an expected exception's message with `match=` or its attributes on `excinfo.value`, as well as its type.
`match=` or `excinfo.value` checks what the exception says. If you write a bare `pytest.raises(ValueError)`, wrong details pass: seeded faults that emptied every error message all survived. The cost is a test that breaks when a message is reworded.

END_TEST_WITH_ASSERT — End each test with an assert and let it return `None`.
With `filterwarnings = ["error"]`, a test that returns a value fails as it should. If you return a comparison such as `x == y`, the test passes whatever the value is. pytest only warns about it. Following this costs nothing.

# Validation

LEAVE_UNIT_UNPATCHED_CHECK — Confirm no `patch()` target in a changed test names a `_private` attribute or the function under test.
BUILD_MOCKS_WITH_SPEC_CHECK — Confirm every `Mock`, `MagicMock`, or `AsyncMock` in a changed test has `spec`, `spec_set`, or `wraps`, or comes from `create_autospec`.
CHECK_EXCEPTION_DETAILS_CHECK — Confirm every `pytest.raises` in a changed test has `match=` or a check on `excinfo.value`.
ENABLE_RUFF_TEST_RULES_CHECK — Run ruff with `PT`, `F631`, `S110`, and `BLE001` on the changed test files and confirm it reports nothing.
