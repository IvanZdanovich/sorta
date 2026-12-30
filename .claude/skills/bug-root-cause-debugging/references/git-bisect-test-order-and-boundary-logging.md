# Git bisect, test order, and boundary logging

GIT_BISECT_RUN_WHEN_IT_WORKED_IN_AN_OLDER_COMMIT — It halves the range each time, so 1,000 commits need about ten runs.
Wrong: read the log and guess the commit. The one with the suspicious title is often innocent.
Check: `git bisect start <bad> <good>`, then `git bisect run bash <script>`, named one commit, and `git bisect reset` ran after it.

BISECT_SCRIPT_EXITS_125_WHEN_COMMIT_CANNOT_BUILD — Code 125 means "skip this commit"; other codes from 1 to 127 mean "bad".
Wrong: let the build error count as the bug. In a probe, commit 8 held the bug, and bisect blamed commit 4, an unrelated broken build.
Check: the script builds or imports first, and exits 125 when that step fails.

BISECT_SCRIPT_AND_NEW_TEST_KEPT_OUTSIDE_THE_REPO — Bisect checks out old commits, where a newly committed test does not exist.
Wrong: run a test file that only the newest commit has. Each old commit fails with "No such file", and the probe blamed commit 2 instead of 8.
Check: the script and the test it runs sit in a folder outside the repository.

TEST_PASSES_ALONE_FAILS_IN_SUITE_MEANS_LEFTOVER_STATE — An earlier test left a file, a global value, or a database row behind.
Wrong: reorder or retry the failing test. The guilty test stays, and the next one to read that state fails.
Check: you named the earlier test, by running the failing one after half of the others, then half of that half.

WAIT_FOR_CONDITION_WITH_TIMEOUT_NOT_FIXED_SLEEP — Read the state again on each try, and name the condition in the timeout error.
Wrong: `sleep(500)` before the assertion. It fails on a loaded CI machine and wastes time on a fast one.
Check: each fixed wait left in a test has a comment that says which known interval it covers.

LOG_INPUT_AND_OUTPUT_AT_EACH_COMPONENT_BOUNDARY_ONCE — One run then shows between which two components the value goes wrong.
Wrong: study one component at a time. You can spend an hour in the API when the CI job never passed the variable on.
Check: each boundary on the path has a line with what went in and what came out.

STACK_TRACE_LOGGED_BEFORE_THE_BAD_CALL — Use it when many callers reach one function; in JavaScript, `new Error().stack` gives the trace.
Wrong: log after the call. If it throws or exits, the line never appears.
Check: the log line comes before the call and holds the arguments and the trace.
