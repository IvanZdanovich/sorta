---
name: bug-root-cause-debugging
description: Use when something fails or behaves wrongly and the cause is not proven yet - a bug report, a failing or flaky test, a crash, a broken build, a regression, or a fix that did not help. Not for slow code; use backend-api-performance or web-performance-testing.
---

# Intent

Produce a fix at the place where the wrong value or state begins, with a run that shows the failure before the fix and none after.
When entries conflict or none applies, gather one more piece of evidence before you change code.

# Steps

FLOW: REPRODUCE → LOCATE → EXPLAIN ↺ LOCATE → FIX → CONFIRM → VALIDATE

REPRODUCE — Reproduce the failure with one command, and read its whole output.
Done when the command fails with the reported symptom, not with a different error. Does it fail only sometimes? If yes, repeat it in a loop and note how often it fails. Can you not reproduce it at all? Then add logging where it happens, and report that the cause is still unknown.

LOCATE — Locate the first place where a value or state is wrong, with `references/git-bisect-test-order-and-boundary-logging.md`.
Done when you can name the last correct point and the first wrong one. Did it work before? If yes, search the history. Does it cross several components? If yes, log at each boundary. Otherwise, follow the wrong value back through its callers.

EXPLAIN — Explain the cause in one sentence of the form "X happens because Y", and test it with one small change.
Done when a prediction made before the test came true. A wrong prediction sends you back to LOCATE with that explanation crossed out.

FIX — Fix the cause with one change, after a test that fails because of it.
Done when the diff holds the test, the fix, and nothing else. If you write the test after the fix, nobody has seen it catch the bug.

CONFIRM — Confirm the fix by running the command from REPRODUCE, then the full test suite.
Done when both pass, and every probe you added is gone. An intermittent failure needs enough repeats to have shown it before.

VALIDATE — Validate the work by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# References

| Situation                                                                              | File                                                       |
| -------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| It worked before, it depends on test order or timing, or it crosses several components | `references/git-bisect-test-order-and-boundary-logging.md` |

# Reasoning Principles

NO_FIX_BEFORE_CAUSE_IS_STATED_AND_TESTED — This holds for small bugs and urgent ones too.
Wrong: change the likely line and see whether the error goes away. The symptom moves, and the cause stays in the code.
Check: the sentence "X happens because Y" was written before the first edit of production code.

FIX_WHERE_WRONG_VALUE_BEGINS_NOT_WHERE_IT_CRASHES — The line in the error message is often far from the mistake.
Wrong: add a null check at the crash. The empty value still reaches every other caller.
Check: no caller above the fix still passes the wrong value.

ONE_CHANGE_PER_EXPERIMENT_THEN_UNDONE_IF_NO_EFFECT — An experiment is any edit made to learn something.
Wrong: try three edits together. The test passes, and nobody knows which edit mattered or what the others broke.
Check: the final diff holds no edit left over from a failed experiment.

FAILING_CODE_COMPARED_WITH_WORKING_SIMILAR_CODE — List each difference, including ones that look harmless, such as versions and settings.
Wrong: skim the working example and adapt it from memory. The one setting you skipped is the cause.
Check: each difference is either tested or ruled out with a reason.

THREE_FAILED_FIXES_MEANS_QUESTION_THE_DESIGN_WITH_USER — Three is a starting point; look for shared state or two parts that must change together.
Wrong: try a fourth fix. Each one exposes the same problem in a new place.
Check: after three failed fixes, the next message to the user is about the design, not another patch.

RETRY_OR_LONGER_TIMEOUT_IS_NOT_A_FIX_WITHOUT_A_CAUSE — Add one only when the cause is outside your code, such as a remote service that drops requests.
Wrong: raise the timeout until the test passes. The race returns on a slower machine.
Check: each new retry or timeout names the outside cause it handles.

SECRET_LOGGED_AS_SET_OR_UNSET_NEVER_ITS_VALUE — Debug output lands in CI logs and chat messages.
Wrong: print the environment to see which variable is missing. Every token in it is now in the log and must be replaced.
Check: no added log line prints a token, a password, or the whole environment.

TEST_COMMAND_RUN_WITHOUT_PIPE_OR_WITH_PIPEFAIL — A shell reports the exit code of the last command in a pipe.
Wrong: run `pytest | tail -5 && echo ok`. It printed success for a failing command, because `tail` itself succeeded.
Check: each pass was read from the test command's own exit code, or the shell had `set -o pipefail`.

# Output Shape

REPORT_CAUSE_PROOF_FIX_AND_WHAT_IS_STILL_UNKNOWN — Four short lines, with a `path:line` for the cause.
Wrong: write "fixed the issue". The user cannot tell a proven cause from a guess that happened to work.
Check: the proof line names the command, its failing result before the fix, and its passing result after.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference file when read.
REVERT_CHECK — Verify the new test fails when the fix alone is undone, and passes when it is back.
LEFTOVER_CHECK — Run `git diff`, and confirm it holds no debug output, no disabled test, and no unrelated change.
