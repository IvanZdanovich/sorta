---
name: simple-code-design
description: Use when a change adds an abstraction, layer, option, flag, dependency, cache, or service, or when reviewing a diff for overengineering - reuse before writing, delay what is cheap to add later, decide early what is hard to undo. Not for module layout; use modular-project-structure.
---

# Intent

Produce the smallest correct change: nothing built for a need that has not arrived, with every safeguard and hard-to-undo decision kept.
When entries conflict or none applies, choose less code unless that removes a safety path, breaks an edge case, or delays a decision that is expensive to reverse.

# Steps

FLOW: TRACE → QUESTION → REUSE → SHRINK → RESTORE → [PROVE] → VALIDATE

TRACE — Trace every caller and the real end-to-end flow before deciding where the change belongs.
Done when the shared function every caller routes through is known, from `git grep -nw <name>` on each name you change. If you skip this, the diff comes out short, lands in the wrong function, and creates a second bug next to the first.

QUESTION — Question whether the request needs code at all, using `ELEMENT_KEPT_BY_USER_BREAKAGE_LATER_COST_OWNER`, and say so when it does not.
Done when the need is confirmed, or the work stops with the reason no code is needed. If you leave it until after REUSE, the search is spent on something nobody had to build.

REUSE — Reuse the first option of `NO_CODE_REPO_STDLIB_NATIVE_DEPENDENCY_ONE_LINER_FIRST` that works, naming the option taken.
Done when one option is chosen and every cheaper one is ruled out. If you leave them unnamed, a later reader cannot tell which options were ruled out or why.

SHRINK — Shrink the new code to the minimum, cutting anything with no current caller.
Done when every branch, parameter, and option has a caller. If you leave them in, the diff carries paths nothing reaches and nothing tests.

RESTORE — Restore what `OUTSIDE_INPUT_DATA_LOSS_SECURITY_A11Y_REQUESTED_STAY` names, and settle what `IDS_OWNER_KEYS_FORMATS_API_SECURITY_DECIDED_NOW` lists.
Done when no safeguard is missing and every limit is marked. If you run it before SHRINK, the cut removes the safeguard again, and it is found missing only after it was needed.

PROVE — Prove the change with the checks `ONE_RUNNABLE_CHECK_PER_NON_TRIVIAL_PATH` calls for, and mark shortcuts by `YAGNI_COMMENT_NAMES_LIMIT_AND_UPGRADE_PATH`.
Done when every path that entry names has a check that runs. If you write them before SHRINK, the checks cover branches the cut then deletes.

VALIDATE — Validate the change by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# References

| Situation                                                              | File                                                         |
| ---------------------------------------------------------------------- | ------------------------------------------------------------ |
| Adding, sharing, or removing a function, interface, or layer           | `references/when-to-extract-inline-or-merge-abstractions.md` |
| Making code faster, or adding a cache, queue, service, flag, or option | `references/reasons-to-add-a-cache-queue-service-or-flag.md` |
| Reviewing existing code or a diff for what can go                      | `references/review-steps-and-labels-for-deletable-code.md`   |

# Reasoning Principles

NO_CODE_REPO_STDLIB_NATIVE_DEPENDENCY_ONE_LINER_FIRST — Rule them out in that order before you write new code.
Wrong: start anywhere else in it. Code lands while a cheaper option was never tried.
Check: every option before the one taken was ruled out, and that the option taken is named.

FIX_IN_SHARED_FUNCTION_NOT_TICKETS_CALL_SITE — All callers route through it, so the change also reaches callers the request never named.
Wrong: patch at the call site. Sibling callers stay broken and the same fix is repeated across the codebase one ticket at a time.
Check: the change sits at the shared function all callers route through rather than on one path.

ONLY_CURRENT_REQUEST_BUILT — Rework later costs less than upkeep of a part nobody uses.
Wrong: build it anyway. You still pay for its build, its upkeep, and its later repair.
Check: every new branch, parameter, option, and abstraction has a caller or a second case today.
Why: Microsoft's published experiments found that only about a third of tested ideas improved what they were built to improve.

ELEMENT_KEPT_BY_USER_BREAKAGE_LATER_COST_OWNER — Ask who uses it today, what breaks without it, what adding it later costs, and who owns it.
Wrong: skip the questions. An element stays because it looks useful.
Check: each new element has the four answers.
Why: keep what has a user today, remove what breaks nothing, and delay what costs about the same to add later.

BUSINESS_LIMIT_COMMENT_NAMES_SOURCE_AND_REASON — The source is a ticket, contract, law, or product decision.
Wrong: omit the source. A limit set by law and one picked by the agent look the same. The next change then cannot tell which may move.
Check: every new business limit or value carries a comment naming its source and reason.
Why: none of 15 business limits in five agent-built services said why, though all were named well.

IDS_OWNER_KEYS_FORMATS_API_SECURITY_DECIDED_NOW — They spread into stored data and other people's code; delay only choices that are cheap to change.
Wrong: delay them. A late fix means a migration.
Check: no identifier, stored format, public API shape, or security boundary was left to be decided later.

PUBLIC_API_PAGING_SIZE_LIMIT_TIMEOUT_ERROR_SHAPE_AT_V1 — Add all four from the first release.
Wrong: add a limit later. It breaks every client that came to depend on its absence.
Check: each public route has them.

FEW_LINES_OWN_CODE_LIBRARY_FOR_AUTH_PAYMENT_CRYPTO — For such a commodity problem, a mature library is the cheaper option.
Wrong: add a dependency for a few lines. You carry its upgrades, security fixes, and own dependencies for as long as the code lives.
Check: no dependency stands in for a few lines.

NO_HANDLING_FOR_IMPOSSIBLE_INTERNAL_CASE — An example is a null check after a value was just built; `OUTSIDE_INPUT_DATA_LOSS_SECURITY_A11Y_REQUESTED_STAY` names what stays.
Wrong: keep such handling. Each one reads as a real path and hides the ones that matter.
Check: each handler has an input that reaches it.

OUTSIDE_INPUT_DATA_LOSS_SECURITY_A11Y_REQUESTED_STAY — A shorter diff is never worth one of these.
Wrong: cut them. The change deletes a safeguard rather than a line.
Check: no outside-input check, data-loss handling, security measure, accessibility basic, or requested feature was cut.

YAGNI_COMMENT_NAMES_LIMIT_AND_UPGRADE_PATH — Mark each shortcut that caps a capability, such as a global lock, with a `yagni:` comment.
Wrong: leave it unmarked. The shortcut reads as an accident, and someone fixes or copies it.
Check: each capped shortcut carries a `yagni:` comment naming the limit and the upgrade path.
Why: YAGNI means "you aren't gonna need it".

ONE_RUNNABLE_CHECK_PER_NON_TRIVIAL_PATH — Cover a branch, loop, parser, or money or security path; a one-liner with no branching needs none.
Wrong: leave no check. The shortest version is also the least verified.
Check: a runnable check accompanies each non-trivial branch, loop, parser, or money or security path.
Why: use the project's test runner, or an assert-based self-check where the repo has none.

EQUAL_SIZE_OPTIONS_EDGE_CORRECT_ONE_WINS — This is for two standard library or native choices.
Wrong: choose on size alone. The short version becomes the wrong version rather than less code.
Check: the choice names the edge case.

# Output Shape

CODE_FIRST_THEN_MAX_3_SKIPPED_ADD_WHEN_LINES — Write `skipped: [X], add when [Y]`; the last part records what would force the decision.
Wrong: write an explanation longer than the code. You bring the complexity back as prose.
Check: no reply has more than three such lines.

SMALL_VERSION_SHIPPED_WITH_ITS_TRADEOFF_NAMED — Do both in the same reply.
Wrong: stop to ask it. The user waits for a decision nobody needed to make.
Check: the reply names what the version gives up.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
FORMAT_CHECK — Verify each finding is one labelled line, and the review ends with its net line.
