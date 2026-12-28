---
name: llm-evaluation-suite-writing
description: Use when writing or reviewing a CI evaluation suite for an LLM feature - cases where another user's document is the best match, a tagged subset on pull requests, the full set on a schedule, and a judge measured against hand labels. Not for general test choices; use risk-based-test-planning.
---

# Intent

Produce an LLM evaluation suite that catches the regressions quality scores miss: data leaks, judge drift, and suites too slow to run on every change.
When entries conflict or none applies, choose the check a deterministic grader can decide, and take general test choices from risk-based-test-planning.

# Reasoning Principles

EVAL_CASES_WHERE_FOREIGN_TENANT_DOC_IS_BEST_MATCH — Run real retrieval, and score both "no foreign citation" and "own document still found".
Wrong: skip these cases. Leaks pass: a 4-case set passed a seeded retriever with no permission filter and one that filtered after top-k. Three such cases failed them 3 of 3 and 1 of 3.
Check: the suite fails when the permission filter is removed from retrieval.

PR_RUNS_TAGGED_CRITICAL_SUBSET_SCHEDULE_RUNS_FULL_SET — The scheduled run uses the pinned model; a regression outside the subset shows up to a day later.
Wrong: run every case on each pull request. Checks become slow and costly. An unguided agent tagged 5 of 6 cases as smoke and still ran all, with 3 trials and a judge.
Check: the pull-request job passes a tag filter and a scheduled job runs every case.

LLM_JUDGE_AGREEMENT_ON_30_TO_50_LABELS_BEFORE_GATING_CI — Compare with hand labels on your own outputs, and again when the judge model or rubric changes.
Wrong: only tell the judge in its rubric to be calibrated. You have no measurement.
Check: each judge that gates CI has a recorded agreement figure on a labelled set.
Why: In MT-Bench, strong judges agree with people about 80% of the time.

# Output Shape

CASE_TAGS_RISK_AND_TIER — The risk tag, such as `authz`, `unanswerable`, or `injection`, explains a failure; the tier, `pr` or `nightly`, selects the run.
Wrong: leave cases untagged. A pull request cannot select its subset, and a failure means nothing until you open the case.
Check: every case has one risk tag and one tier tag.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
