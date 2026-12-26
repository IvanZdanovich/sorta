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

QUESTION — Question whether the request needs code at all, using `JUDGE_ELEMENT_BY_FOUR_QUESTIONS`, and say so plainly when it does not.
Done when the need is confirmed, or the work stops with the reason no code is needed. If you leave it until after REUSE, the search is spent on something nobody had to build.

REUSE — Reuse the first option of `RULE_OUT_CHEAPER_OPTIONS` that works, naming the option taken.
Done when one option is chosen and every cheaper one is ruled out. If you leave them unnamed, a later reader cannot tell which options were ruled out or why.

SHRINK — Shrink the new code to the minimum, cutting anything with no current caller.
Done when every branch, parameter, and option has a caller. If you leave them in, the diff carries paths nothing reaches and nothing tests.

RESTORE — Restore whatever `KEEP_SAFETY_PATHS` and `DECIDE_HARD_TO_UNDO_NOW` name that the cut removed, and mark each capped shortcut under `MARK_CAPPED_SHORTCUTS`.
Done when no safeguard is missing and every limit is marked. If you run it before SHRINK, the cut removes the safeguard again, and it is found missing only after it was needed.

PROVE — Prove the change with the runnable checks `LEAVE_ONE_RUNNABLE_CHECK` calls for.
Done when every path that entry names has a check that runs. If you write them before SHRINK, the checks cover branches the cut then deletes.

VALIDATE — Validate the change by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# Reasoning Principles

RULE_OUT_CHEAPER_OPTIONS — Rule out no code, repo code, the standard library, a native feature, an installed dependency, and a one-liner, in that order, before writing new code.
The order puts the cheaper options first. If you start anywhere else in it, code lands while a cheaper option was never tried. The cost is search time before the first line is written.

FIX_THE_SHARED_FUNCTION — Fix the shared function all callers route through, not the one path the ticket names.
If you patch at the call site, sibling callers stay broken and the same fix is repeated across the codebase one ticket at a time. The cost is a wider change that touches callers the request never named.

BUILD_ONLY_WHAT_IS_ASKED — Build only what the current request needs.
Microsoft's published experiments found that only about a third of tested ideas improved what they were built to improve. If you build it anyway, you still pay for its build, its upkeep, and its later repair. The cost is rework when the later need turns out to be real.

JUDGE_ELEMENT_BY_FOUR_QUESTIONS — Judge each new element by four questions: who uses it today, what breaks without it, what adding it later costs, and who owns it.
Keep what has a user today, remove what breaks nothing, and delay what costs about the same to add later. If you skip the questions, an element stays because it looks useful. The cost is a minute of checking per element.

INLINE_UNTIL_SECOND_CASE — Inline until a second real case exists.
Every reader has to follow each layer of code. If you add an interface with one implementation, or a registry with one entry, you ship flexibility nobody uses. The cost is a refactor when the second case arrives.

EXTRACT_AT_THIRD_REAL_USE — Extract shared code at the third real use with one stable shape, and leave the copy standing at two.
Code that looks alike often holds different decisions. If you merge it early, it joins callers that later change for different reasons. The cost is two copies to edit by hand until the third use arrives.

UNIFY_REPEATED_KNOWLEDGE_NOW — Unify a fact, rule, or constant stated in two places at once, whatever the count of uses.
The test is whether one copy must always change when the other does, for the same reason. If you leave them apart, one copy is updated and the other is forgotten. The cost is a shared source that both places now depend on.

STATE_SOURCE_OF_BUSINESS_VALUES — State beside each business limit or value where it comes from, such as a ticket, contract, law, or product decision, and why it has that number.
None of 15 business limits in five agent-built services said why, though all were named well. If you omit the source, a limit set by law and one picked by the agent look the same. The next change then cannot tell which may move. The cost is a comment per value.

INLINE_FLAGGED_ABSTRACTION — Inline a shared function back into its callers once it gains a flag or mode parameter that serves one caller.
Then delete the branches each caller does not use. If you leave it shared, every caller pays to read the conditions of the others. The cost is repeated lines until a real common shape shows.

MERGE_FORWARDING_LAYERS — Merge a layer that only forwards calls into the layer it calls.
A layer earns its name only by knowing something the next one does not. If you keep a forwarding layer, readers learn a name with nothing behind it. The cost is losing a place where logic could have gone later.

DECIDE_HARD_TO_UNDO_NOW — Decide now whatever is expensive to reverse: record identifiers, owner keys on rows, stored formats, public API shape, and security boundaries.
Delaying is for choices that are cheap to change. These spread into stored data and into other people's code. If you delay them, a late fix means a migration. The cost is design time spent before the need is proven.

BOUND_PUBLIC_CONTRACTS — Bound every public API from its first release with paging, a size limit, a timeout, and one error shape.
If you add a limit later, it breaks every client that came to depend on its absence. The cost is a few extra lines on an API that has one caller today.

TAKE_FREE_BETTER_SHAPE — Take the better data structure or query shape when it costs no extra code.
A keyed lookup in place of a list scan is one example, and a query with a row limit is another. The entry yields as soon as the better shape needs extra code. If you pass these up, that is not restraint, because nothing was saved.

OPTIMIZE_ONLY_MEASURED_MISSES — Optimize only when a stated target is missed and a measurement names the one part that dominates.
A guess about where time goes is usually wrong. If you tune from a guess, you add code to a part that was never slow. The cost is that a real slowdown waits until someone measures it.

REMOVE_WORK_BEFORE_ADDING — Remove work before adding machinery: cut the call, fix the query or data structure, use a bigger machine, then add a cache.
The early steps make the code both faster and smaller. If you add a cache or a queue first, you add a second copy of the truth that can disagree with the first. The cost is a slower first fix when the cache was the right answer.

GIVE_CACHE_AN_OFF_PATH — Give every cache a size limit, an expiry time, and a tested path that works with the cache empty or off.
If you skip that path, the system quietly comes to need the cache, and an empty cache becomes an outage. The cost is one more test and one more setting.

NAME_REASON_FOR_MOVING_PART — Name the present reason, the owner, and the removal path for each new cache, queue, service, flag, or option.
Each one adds states that every later change must reason about. If you add it without a reason, it stays after the reason is gone. The cost is a line of record per addition.

GIVE_FLAGS_OWNER_AND_EXPIRY — Give each release flag an owner, a removal date, and a name never used before.
An old flag keeps dead code reachable. If you reuse its name, you can switch that old code on in production. The cost is cleanup work that someone must be assigned.

REPLACE_UNCHANGED_OPTIONS — Replace an option that nobody sets away from its default with a constant.
Most users keep the default. If you keep such an option, it doubles the states to test. The cost is a code change when someone does need another value. `LEAVE_KNOBS_FOR_HARDWARE_DRIFT` names the exception.

LEAVE_KNOBS_FOR_HARDWARE_DRIFT — Leave a tuning setting for real-world drift such as clock skew, sensor offset, or hardware timing.
On physical hardware, such a constant was never constant. If you hard-code it, the short version breaks when it meets that hardware. The cost is one setting more than the shortest version needs.

WRITE_FEW_LINES_YOURSELF — Write the few lines yourself rather than add a dependency, except for commodity problems such as authentication, payments, or cryptography.
For a commodity problem, a mature library is the cheaper option. If you add a dependency for a few lines, you carry its upgrades, security fixes, and own dependencies for as long as the code lives. The cost is owning those lines.

CUT_IMPOSSIBLE_CASE_HANDLING — Cut handling for a case that cannot happen inside code the program controls.
A null check after a value was just built is one example, and a fallback for an error nothing raises is another. `KEEP_SAFETY_PATHS` names what stays. If you keep such handling, each one reads as a real path and hides the ones that matter.

KEEP_SAFETY_PATHS — Keep checks on input from outside the program, data-loss handling, security, accessibility basics, and anything explicitly requested.
A shorter diff is never worth one of these. If you cut them, the change deletes a safeguard rather than a line. The cost is a diff longer than the shortest one possible.

MARK_CAPPED_SHORTCUTS — Mark a shortcut that caps a capability with a `yagni:` comment naming the limit and the upgrade path.
YAGNI means "you aren't gonna need it". A global lock or a nested scan over a whole list are examples. If you leave it unmarked, the shortcut reads as an accident, and someone fixes or copies it. The cost is one comment line per shortcut.

LEAVE_ONE_RUNNABLE_CHECK — Leave one runnable check behind any non-trivial branch, loop, parser, or money or security path.
Use the project's test runner, or an assert-based self-check where the repo has none. The entry yields for a one-liner with no branching, which cannot fail in an interesting way. If you leave no check, the shortest version is also the least verified.

PICK_EDGE_CORRECT_ON_TIES — Pick the option correct on edge cases when two standard library or native choices are the same size.
If you choose on size alone, the short version becomes the wrong version rather than less code.

INVESTIGATE_BEFORE_DELETING — Investigate why puzzling code exists before deleting it, and then delete it.
If you delete it unread, it takes a fix for a forgotten bug with it. If you keep it unread, it stays forever because nobody dares touch it. The cost is time in the history and the callers before the cut.

DELETE_BEFORE_EXTRACTING — Delete unused code first, inline single-use abstractions second, and extract new structure last.
Deleting and inlining remove concepts, and extracting adds one. If you extract first, the new structure is shaped around code that should have gone. The cost is a cleanup that looks unfinished between steps.

START_REVIEW_AT_GRAND_NAMES — Start a review at anything named framework, platform, engine, manager, or base, and at changes adding more files than behaviours.
These signs find overengineered code faster than a metric does. If you rely on size and complexity limits, it passes them, because each small piece looks simple alone. The cost is a false alarm on a name that was earned.

# Output Shape

REPORT_FINDINGS_ONE_PER_LINE — Report each finding on one line as `L<line>: <label> <what>. <replacement>.`, or `<file>:L<line>: ...` across files.
One line per finding lets a reader scan and act. If you write findings in prose, they become an essay about the code. The cost is no room for reasoning on the line.

LABEL_FINDINGS_FROM_SET — Label every finding `delete`, `stdlib`, `native`, `yagni`, `inline`, or `shrink`, each with one meaning across every review.
`delete` is dead code with nothing in its place. `stdlib` and `native` name the replacement. `yagni` is built for a need not here yet. `inline` is a one-case or forwarding abstraction, and `shrink` is the same logic in fewer lines.

CLOSE_REVIEW_WITH_NET_SCORE — Close a review with `net: -<N> lines possible`, or `Lean already. Ship.` when there is nothing to cut.
The closing line gives the review a final result. If you omit it, a careful pass cannot be told from one that looked at nothing.

GIVE_CODE_BEFORE_NOTES — Give code first, then at most three lines shaped `skipped: [X], add when [Y]`.
The `add when` part records what would force the delayed decision. If you write an explanation longer than the code, you bring the complexity back as prose. The cost is reasoning the reader does not get unless they ask.

SHIP_SMALL_VERSION_WITH_TRADEOFF — Ship the small version and name what it gives up in the same reply.
The default already answers the question. If you stop to ask it, the user waits for a decision nobody needed to make. The cost is a second round when the user wanted the larger version.

# Validation

RULE_OUT_CHEAPER_OPTIONS_CHECK — Confirm every option before the one taken was ruled out, and that the option taken is named.
FIX_THE_SHARED_FUNCTION_CHECK — Verify the change sits at the shared function all callers route through rather than on one path.
BUILD_ONLY_WHAT_IS_ASKED_CHECK — Confirm every new branch, parameter, option, and abstraction has a caller or a second case today.
EXTRACT_AT_THIRD_REAL_USE_CHECK — Verify each newly extracted helper has three real uses, or holds one fact that was stated twice.
DECIDE_HARD_TO_UNDO_NOW_CHECK — Confirm no identifier, stored format, public API shape, or security boundary was left to be decided later.
OPTIMIZE_ONLY_MEASURED_MISSES_CHECK — Verify each speed change names a missed target and a measurement, and each cache has a limit, an expiry, and a tested off path.
NAME_REASON_FOR_MOVING_PART_CHECK — Confirm each new cache, queue, service, flag, option, or dependency names its present reason, owner, and removal path.
KEEP_SAFETY_PATHS_CHECK — Confirm no outside-input check, data-loss handling, security measure, accessibility basic, or requested feature was cut.
MARK_CAPPED_SHORTCUTS_CHECK — Verify each capped shortcut carries a `yagni:` comment naming the limit and the upgrade path.
STATE_SOURCE_OF_BUSINESS_VALUES_CHECK — Confirm every new business limit or value carries a comment naming its source and reason.
LEAVE_ONE_RUNNABLE_CHECK_CHECK — Confirm a runnable check accompanies each non-trivial branch, loop, parser, or money or security path.
FORMAT_CHECK — Verify review findings match `REPORT_FINDINGS_ONE_PER_LINE` and `LABEL_FINDINGS_FROM_SET` and end with the `CLOSE_REVIEW_WITH_NET_SCORE` line.
