---
name: screen-usability-review
description: Use when reviewing the usability of a screen, flow, or feature in a web or mobile app - from running UI, screenshots, or front-end code - or when asked to critique or improve a user experience. Not for building a form; use form-ux-design.
---

# Intent

Produce a usability review whose every problem names a heuristic, a severity, and the step where a user meets it, with the problems a review cannot settle marked for user testing.
When entries conflict or none applies, choose the problem a real user meets on the main task over a stylistic preference.

# References

| Situation                                                   | File                                                         |
| ----------------------------------------------------------- | ------------------------------------------------------------ |
| Choosing test values for names, counts, lists, and cut text | `references/worst-case-names-counts-lists-and-truncation.md` |

# Reasoning Principles

PROBLEM_NAMES_ONE_NIELSEN_HEURISTIC_AND_USER_IMPACT — Use one of Nielsen's ten, such as visibility of system status; a violation is not automatically a problem.
Wrong: name none. The finding reads as taste. NN/g notes a violation is not automatically a problem, so state the user impact too.
Check: every reported problem names one heuristic.
Why: The ten heuristics, last revised by NN/g in January 2024, give each finding a shared reason a team can agree or argue with.

SEVERITY_0_TO_4_BY_FREQUENCY_IMPACT_LEARNABILITY — 0 is not a problem, 1 cosmetic, 2 minor, 3 major, and 4 must be fixed before release.
Wrong: leave out severity. A typo and a dead-end checkout compete equally.
Check: every problem has a 0–4 severity and the table is sorted by it.

TASK_FLOW_WALKED_TWICE_LEARN_THEN_JUDGE — NN/g's procedure separates learning from judging.
Wrong: review screens out of order. You miss problems that appear between steps, such as lost input or a missing back path.
Check: the notes on problems come from the second walk.

REVIEW_SCOPED_TO_TASKS_USERS_DEVICES_1_TO_2_HOURS — Agree the named tasks, user groups, and devices before starting.
Wrong: do not scope the review. It drifts toward whatever screen is open.
Check: the report states its scope.

PROBLEM_CITES_SCREEN_STEP_AND_LIKELY_USER_ACTION — Evidence lets a reader check the claim and reproduce it.
Wrong: review from code alone. You see states a user may never reach and miss ones the code does not show.
Check: every problem names its screen, step, and the user behaviour expected.

MODEL_FOUND_PROBLEM_CONFIRMED_IN_RUNNING_PRODUCT — Treat your own findings as candidates too; studies disagree on how many issues models find.
Wrong: report model findings as facts. In a 2025 comparison, 24.3% of GPT-4o's issues were false.
Check: each model finding was seen in the product.
Why: in the same comparison, GPT-4o found only 21.2% of the issues experts found. Another study found GPT-4 weaker once designs had been improved.

FIVE_USER_TEST_FOR_MAJOR_OR_UNSETTLED_PROBLEMS — A review predicts problems, and a test shows them; numbers for comparison need at least 20 users.
Wrong: argue an unsettled question among reviewers. NN/g reports that five users find almost as many problems as many more.
Check: each open question names a test.

EMPTY_LOADING_ERROR_PARTIAL_OFFLINE_OVERFULL_STATES — Read these branches in the code and force each one, often with mocks; this is practitioner consensus.
Wrong: judge only mockups and demo data. You see the happy state. Most dead ends live in other states, such as an empty list with no next step or a hidden retry.
Check: the review lists the empty, loading, and error state of each reviewed screen.

LAYOUT_JUDGED_WITH_40_CHAR_NAMES_0_AND_5000_ROWS — Use long names, translations about a third longer, zero items, and thousands of items.
Wrong: a name has 40 characters, or a German label is about a third longer than English. Buttons that looked fine break. A list with 5,000 rows shows missing search or paging.
Check: each screen was seen with extreme content.

FEEDBACK_NONE_UNDER_0_1S_BUSY_AT_1S_PERCENT_AT_10S — NN/g sets the limits at 0.1, 1, and 10 seconds; a percent-done bar also has a cancel.
Wrong: show only a spinner on a 30-second export. Users are unsure whether it hangs, and they click again.
Check: each action's delay was timed on a throttled network before rating.

MAIN_FLOW_WITH_THROTTLED_NETWORK_AND_SLOW_CPU — Double submissions, frozen buttons, and missing loading states appear only when responses take seconds.
Wrong: test only on a fast office network. A missing pending state looks fine.
Check: one pass ran with DevTools throttling.

FLOW_ENTERED_BY_DEEP_LINK_REFRESH_AND_BACK_BUTTON — Users arrive from shared links, refresh mid-checkout, and press back after paying.
Wrong: a flow keeps its state only in memory. It loses input or repeats a payment step.
Check: each reviewed flow was entered by deep link, refresh, and back.

UNDO_FOR_REVERSIBLE_CONFIRMATION_FOR_PERMANENT — A confirmation names the object, such as "Delete 14 invoices?"; an undo needs soft delete.
Wrong: confirm often. NN/g warns users click automatically, so dialogs stop preventing errors.
Check: no reversible action asks for confirmation.

CONTROL_THAT_DOES_NOT_LOOK_CLICKABLE_IS_FLAGGED — This covers flat text buttons and links without underline or colour.
Wrong: accept a flat design because it looks clean in review. It slows every user.
Check: each control on the screen was checked for a visible sign that it can be clicked.
Why: In an NN/g eye-tracking study, users spent 22% more time and made 25% more fixations on pages with weak signifiers.

DECEPTIVE_PATTERN_IS_SEVERITY_4 — This covers preselected consent, a hidden cancel path, and shaming opt-out wording.
Wrong: a product uses them. They raise conversion in the short term and break trust and law.
Check: each one found is rated 4.
Why: the EU Digital Services Act Article 25 bans interfaces that deceive or manipulate users, and GDPR treats preselected boxes as no consent.

THREE_TO_FIVE_BLIND_REVIEWS_BEFORE_MERGING — Several model runs with different personas widen the set.
Wrong: rely on a single evaluator, even an expert or a model review. You miss problems.
Check: each reviewer finished without seeing the others.

# Output Shape

PROBLEM_TABLE_SORTED_BY_SEVERITY — Each row carries its heuristic, severity, place, and evidence, as below.
Wrong: write the findings as prose. The team cannot see which one to fix first.
Check: a team can sort out the rows without the reviewer.

```markdown
| Sev | Heuristic | Where | Problem and evidence | Suggestion |
|---|---|---|---|---|
| 4 | Error recovery | Checkout, payment step | Card error clears the whole form; user must retype address | Keep entered fields; mark only the card field |
| 2 | Visibility of system status | Upload dialog | No progress after "Upload"; users click again | Show progress and disable the button |
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
