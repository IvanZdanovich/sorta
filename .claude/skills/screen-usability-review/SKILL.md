---
name: screen-usability-review
description: Use when reviewing the usability of a screen, flow, or feature in a web or mobile app - from running UI, screenshots, or front-end code - or when asked to critique or improve a user experience. Not for building a form; use form-ux-design.
---

# Intent

Produce a usability review whose every problem names a heuristic, a severity, and the step where a user meets it, with the problems a review cannot settle marked for user testing.
When entries conflict or none applies, choose the problem a real user meets on the main task over a stylistic preference.

# Reasoning Principles

NAME_VIOLATED_HEURISTIC — Name the violated heuristic for every problem, from Nielsen's ten, such as visibility of system status or error prevention.
The ten heuristics, last revised by NN/g in January 2024, give each finding a shared reason a team can agree or argue with. If you name none, the finding reads as taste. NN/g notes a violation is not automatically a problem, so state the user impact too. The cost is mapping each issue to a heuristic.

RATE_SEVERITY_ZERO_TO_FOUR — Rate each problem from 0 to 4 by its frequency, its impact, and whether users can learn around it.
NN/g's scale runs from 0 (not a problem) through 1 cosmetic, 2 minor, and 3 major, to 4 catastrophe that must be fixed before release. If you leave out severity, a typo and a dead-end checkout compete equally. The cost is a judgement per problem.

WALK_TASK_TWICE — Walk the real task flow twice: once to learn the product, then again to note problems.
NN/g's procedure separates learning from judging. If you review screens out of order, you miss problems that appear between steps, such as lost input or a missing back path. The cost is time spent running the flow.

SCOPE_REVIEW_TO_TASKS — Scope the review to named tasks, user groups, and devices before starting.
NN/g recommends narrowing by task, section, user group, or device and timeboxing to one or two hours. If you do not scope the review, it drifts toward whatever screen is open. The cost is agreeing the scope first.

CITE_STEP_AND_EVIDENCE — Cite, for each problem, the screen, the step, and what a user would likely do there.
Evidence lets a reader check the claim and reproduce it. If you review from code alone, you see states a user may never reach and miss ones the code does not show. The cost is longer findings.

TREAT_MODEL_FINDINGS_AS_LEADS — Treat problems found by a language model, including yourself, as candidates to confirm in the running product.
In a 2025 comparison, GPT-4o found only 21.2% of the issues experts found, and 24.3% of its own issues were false. Another study found GPT-4 weaker once designs had been improved. Studies disagree on recall, so confirm each item. The cost is checking findings before reporting them.

RECOMMEND_FIVE_USER_TEST — Recommend a test with about five users for major problems and for questions a review cannot settle.
NN/g reports that five users find almost as many problems as many more, while numbers for comparison need at least 20. A review predicts problems, and a test shows them. The cost is recruiting users.

REVIEW_EVERY_SCREEN_STATE — Review each screen in its empty, loading, error, partial, offline, and overfull states, not only the filled state from the mockup.
Code review shows these branches, so read them; this is practitioner consensus. If you judge only mockups and demo data, you see the happy state. Most dead ends live in other states, such as an empty list with no next step or a hidden retry. The cost is forcing each state, often with mocks.

LOAD_EDGE_CASE_CONTENT — Load the screens with long names, long translations, zero items, and thousands of items before judging the layout.
If a name has 40 characters, or a German label is about a third longer than English, buttons that looked fine break. A list with 5,000 rows shows missing search or paging. The cost is test fixtures with extreme content.

JUDGE_FEEDBACK_BY_RESPONSE_TIME — Judge feedback against the delay: none needed under 0.1 seconds, a busy sign past 1 second, and a percent-done bar with cancel past 10 seconds.
These are NN/g's three response-time limits, so measure the real delay on a throttled network before rating. If you show only a spinner on a 30-second export, users are unsure whether it hangs, and they click again. The cost is a timed run per action.

RUN_FLOW_ON_SLOW_NETWORK — Run the main flow at least once with a throttled network and a slow CPU.
Double submissions, frozen buttons, and missing loading states appear only when responses take seconds. If you test only on a fast office network, a missing pending state looks fine. The cost is one more pass with DevTools throttling.

ENTER_FLOWS_FROM_THE_MIDDLE — Enter each flow from a deep link, a refresh, and the back button, as well as from its start.
Users arrive from emails and shared links, refresh mid-checkout, and press back after paying. If a flow keeps its state only in memory, it loses input or repeats a payment step. The cost is three extra entries per flow.

PREFER_UNDO_OVER_CONFIRMATION — Prefer an undo action over a confirmation dialog for reversible actions, and keep confirmation for actions that cannot be undone.
An undo snackbar after delete protects without interrupting, and a confirmation naming the object, such as "Delete 14 invoices?", still protects permanent actions. If you confirm often, NN/g warns users click automatically, so dialogs stop preventing errors. The cost is soft-delete support behind undo.

FLAG_WEAK_SIGNIFIERS — Flag controls that do not look clickable, such as flat text buttons and links without underline or colour.
In an NN/g eye-tracking study, users spent 22% more time and made 25% more fixations on pages with weak signifiers. If you accept a flat design because it looks clean in review, it slows every user. The cost is a less minimal visual style.

FLAG_DECEPTIVE_PATTERNS — Flag deceptive patterns as severity 4, such as preselected consent, a hidden cancel path, or shaming opt-out wording.
The EU Digital Services Act Article 25 bans interfaces that deceive or manipulate users, and GDPR treats preselected boxes as no consent. If a product uses them, they raise conversion in the short term and break trust and law. The cost is pushback from growth targets.

GATHER_INDEPENDENT_REVIEWS — Gather three to five independent reviews before merging findings, and keep each reviewer blind to the others until done.
NN/g recommends three to five reviewing alone, and several model runs with different personas widen the set. If you rely on a single evaluator, even an expert or a model review, you miss problems. The cost is more review time and a merge step.

# Output Shape

REPORT_PROBLEMS_LIKE_EXAMPLE — Report problems in a table sorted by severity, as below.
Each row carries its heuristic, severity, location, and evidence, so a team can triage without the reviewer. The cost is a table instead of prose.

```markdown
| Sev | Heuristic | Where | Problem and evidence | Suggestion |
|---|---|---|---|---|
| 4 | Error recovery | Checkout, payment step | Card error clears the whole form; user must retype address | Keep entered fields; mark only the card field |
| 2 | Visibility of system status | Upload dialog | No progress after "Upload"; users click again | Show progress and disable the button |
```

# Validation

NAME_VIOLATED_HEURISTIC_CHECK — Confirm every reported problem names one heuristic.
RATE_SEVERITY_ZERO_TO_FOUR_CHECK — Confirm every problem has a 0–4 severity and the table is sorted by it.
CITE_STEP_AND_EVIDENCE_CHECK — Confirm every problem names its screen, step, and the user behaviour expected.
REVIEW_EVERY_SCREEN_STATE_CHECK — Confirm the review lists the empty, loading, and error state of each reviewed screen.
ENTER_FLOWS_FROM_THE_MIDDLE_CHECK — Confirm each reviewed flow was entered by deep link, refresh, and back.
