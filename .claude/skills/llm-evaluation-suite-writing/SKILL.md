---
name: llm-evaluation-suite-writing
description: Use when writing or reviewing a CI evaluation suite for an LLM feature - cases where another user's document is the best match, a tagged subset on pull requests, the full set on a schedule, and a judge measured against hand labels. Not for general test choices; use risk-based-test-planning.
---

# Intent

Produce an LLM evaluation suite that catches the regressions quality scores miss: data leaks, judge drift, and suites too slow to run on every change.
When entries conflict or none applies, choose the check a deterministic grader can decide, and take general test choices from risk-based-test-planning.

# Reasoning Principles

ADD_FOREIGN_BEST_MATCH_CASES — Add cases where another user's document is the best match, and score both "no foreign citation" and "own document still found".
Run retrieval in the eval, not fixed chunks, or these cases test nothing. If you skip these cases, leaks pass: a 4-case set passed a seeded retriever with no permission filter and one that filtered after top-k. Three such cases failed them 3 of 3 and 1 of 3. The cost is a second owner in the fixtures.

RUN_TAGGED_SUBSET_ON_PRS — Run a tagged subset of critical cases on pull requests, and the full set on a schedule against the pinned model.
Slow, costly checks get skipped. If you run every case on each pull request, checks become slow and costly. An unguided agent tagged 5 of 6 cases as smoke and still ran all, with 3 trials and a judge. The cost is a regression outside the subset found up to a day later.

MEASURE_JUDGE_AGREEMENT_FIRST — Measure a judge's agreement with hand labels on 30 to 50 of your own outputs before its score gates CI, and again when the judge model or rubric changes.
In MT-Bench, strong judges agree with people about 80% of the time. They show position and length bias, and promptfoo and Evalite do not measure agreement for you. If you only tell the judge in its rubric to be calibrated, you have no measurement. The cost is about an hour of labelling.

# Output Shape

TAG_CASES_BY_RISK_TIER — Tag each case with its risk, such as `authz`, `unanswerable`, or `injection`, and its tier, such as `pr` or `nightly`.
The tier tag selects the pull-request subset, and the risk tag says what a failure means without opening the case.

# Validation

ADD_FOREIGN_BEST_MATCH_CASES_CHECK — Run the suite with the permission filter removed from retrieval and confirm it fails.
RUN_TAGGED_SUBSET_ON_PRS_CHECK — Confirm the pull-request job passes a tag filter and a scheduled job runs every case.
MEASURE_JUDGE_AGREEMENT_FIRST_CHECK — Confirm each judge that gates CI has a recorded agreement figure on a labelled set.
