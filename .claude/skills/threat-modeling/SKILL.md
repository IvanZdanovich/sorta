---
name: threat-modeling
description: Use when designing or reviewing a feature, service, or integration that adds a trust boundary - new endpoints, external callers, file or webhook inputs, data stores, third-party services, or permissions - to tie each threat to a defence and a test. Not for writing security tests; use web-security-development.
---

# Intent

Produce a short threat list for a change, where every threat crossing a trust boundary has one response, an owner, and a test for each mitigation.
When entries conflict or none applies, choose the reading that names a concrete attacker and boundary over a generic checklist item.

# Steps

FLOW: SCOPE → DRAW → LIST → ANSWER → TRACK

SCOPE — Scope the change as `MODEL_ONE_CHANGE_IN_ONE_SESSION` describes: what it adds or alters, who calls it, and what data it touches.
Done when the attacker types and the assets are named, and `MODEL_FOR_NEW_BOUNDARY_DATA_OR_ACTOR_ELSE_CHECKLIST` has picked a model or a checklist.

DRAW — Draw the diagram as `DATA_FLOW_AND_TRUST_BOUNDARIES_DRAWN_FIRST` describes.
Done when every crossing is visible, with callers, processes, and stores named, and each endpoint note says what it checks.

LIST — List threats with `SIX_STRIDE_PROMPTS_PER_BOUNDARY_CROSSING_FLOW`, then add domain abuse cases and the threat-class entries that match.
Done when each crossing has been walked and each threat names its attacker and target.

ANSWER — Answer each threat with one response, a rank, a fix cost, and for mitigations the test that guards them.
Done when no threat lacks a response or an owner.

TRACK — Track each mitigation and test as work in the same change or a linked issue.
Done when a reviewer can find every mitigation's test or issue from the threat list.

# References

| Situation                                                             | File                                                           |
| --------------------------------------------------------------------- | -------------------------------------------------------------- |
| Scoping, ranking, or storing the model, or reviewing a generated list | `references/stride-session-order-ranking-and-model-storage.md` |
| The change adds an endpoint, a cache, a URL fetcher, or a webhook     | `references/tenant-cache-ssrf-and-webhook-threats.md`          |
| A model reads outside text, calls tools, or renders output            | `references/llm-tool-prompt-injection-and-agent-threats.md`    |
| The change touches deep links, WebViews, SDKs, vendors, or CI         | `references/deep-link-webview-vendor-and-ci-threats.md`        |

# Reasoning Principles

MODEL_ONE_CHANGE_IN_ONE_SESSION — A session is about one hour, by practitioner consensus.
Wrong: model the whole system. It never finishes.
Check: the model names one change.
Why: trained students found only 1.8 valid threats per hour. The Threat Modeling Manifesto asks for iterations over manageable parts, and OWASP A06:2025 ties modeling to refinement sessions.

MODEL_FOR_NEW_BOUNDARY_DATA_OR_ACTOR_ELSE_CHECKLIST — For other changes, use only the object-access and writable-field points.
Wrong: model every change. Models get skipped; if you use a checklist for a new boundary, you miss the new flow.
Check: the choice names what is new.
Why: this split is practitioner consensus with no published measurement.

DATA_FLOW_AND_TRUST_BOUNDARIES_DRAWN_FIRST — Text in a code block can hold the diagram.
Wrong: list threats without the diagram. You cover the parts that were easy to think of.
Check: the threat list has a data flow with trust boundaries marked.

SIX_STRIDE_PROMPTS_PER_BOUNDARY_CROSSING_FLOW — Skip the separate per-element pass.
Wrong: walk every element as well. You write more prompts and find no more threats.
Check: every flow crossing a boundary has at least one STRIDE prompt considered.
Why: a replication with 45 students found no significant difference between the two. Per-flow needs 48, 54, and 48 prompts against 68, 64, and 65.

ABUSE_CASES_REFUND_INVITE_QUOTA_AFTER_STRIDE — Ask someone who knows how users misuse the product.
Wrong: stop at STRIDE. You can miss much.
Check: the list has threats from the product's own domain.
Why: in a three-year study, teams using STRIDE overlooked 64 to 69% of the threats, and 19 to 24% of those they reported were wrong.

UNDESCRIBED_CHECK_ASSUMED_WEAK_AND_LABELLED — Write its threat with the word assumed, and ask the author.
Wrong: leave out the label. A guess reads as a fact.
Check: every threat written for an undescribed check carries the word assumed and a question for the author.
Why: From notes that listed only endpoint names, the analyst still reported all 36 seeded flaws, and 333 of 388 findings carried the label.

ONE_RESPONSE_MITIGATE_ELIMINATE_TRANSFER_ACCEPT — Transfer and accept need a named owner for the risk that remains.
Wrong: a threat gets no response. It stays open in silence.
Check: every threat has one response, and accepted or transferred risk names an owner.

MITIGATION_NAMES_TEST_THAT_FAILS_WITHOUT_IT — Remove the mitigation, and that test must fail.
Wrong: a mitigation has no test. It can disappear in a later edit unseen.
Check: every mitigated threat names an existing test or a tracked issue to write one.
Why: in one seeded web service, the project's own tests caught 16 of 16 removed defences, and scanners caught 2.

THREAT_LIST_CHANGES_WITH_BOUNDARY_OR_FLOW — Edit it in the same change.
Wrong: leave the list behind. It describes a system that no longer exists.
Check: the diff holds the design and the list.

CHECK_THEN_ACT_LIMIT_HAS_RACE_THREAT_AND_ATOMIC_ANSWER — It covers coupons, balances, quotas, and invites; answer with a conditional UPDATE, a row lock, or a unique insert.
Wrong: check the coupon, then mark it used. 30 simultaneous redeems succeeded a median 27 times.
Check: every check-then-act limit in the change has a race threat and an atomic answer.
Why: that held in 50 of 50 PostgreSQL 18.6 trials, and each atomic form gave exactly 1.

WORKFLOW_STEP_CALLED_DIRECTLY_WITHOUT_EARLIER_ONES — Check the state stored on the server at each step; STRIDE has no prompt for this.
Wrong: trust the path the client took. A caller can run a later step directly.
Check: every multi-step workflow has a test that calls the last step first.
Why: OWASP API6:2023 names unrestricted access to sensitive business flows, and STRIDE has no prompt for a skipped step.

OBJECT_ID_ENDPOINT_TESTED_WITH_SECOND_TENANT — Look also in caches, search indexes, exports, and background jobs.
Wrong: test only as the owner. A missing tenant filter passes each such test.
Check: every endpoint that takes an object id has a test where a second tenant's user gets a refusal and no data.
Why: broken access control is first in OWASP 2025, found in 100% of tested applications.

WRITE_ENDPOINT_LISTS_SETTABLE_FIELDS — Refuse role, tenant, and price from the request body.
Wrong: a handler applies the body as one update. A member can send role=admin.
Check: every write endpoint names its settable fields and has a test that sends role and tenant fields.
Why: OWASP API3:2023 covers property-level authorization; test with a PATCH that carries an extra field.

CHECK_THAT_ERRORS_OR_TIMES_OUT_DENIES — Test it by making the dependency fail.
Wrong: let the request through when the permission service is down. An attacker only has to slow it.
Check: each check has a failure test that expects a refusal.
Why: OWASP added this as A10:2025, Mishandling of Exceptional Conditions.

# Output Shape

THREAT_TABLE — One row per threat keeps each decision visible, as below.
Wrong: write the threats in prose. A missing response or test is hard to see.
Check: each threat has all six columns.

```markdown
| Threat | Boundary | STRIDE | Response | Rank | Test |
|---|---|---|---|---|---|
| Other tenant reads an invoice by id | API ↔ client | I | mitigate: owner check | high | test_other_tenant_cannot_read_invoice |
| Webhook replayed | provider ↔ API | T | mitigate: signed timestamp and stored event id | medium | test_webhook_rejects_old_and_duplicate_event |
| Coupon redeemed twice at once | API ↔ database | none fits | mitigate: conditional update | high | test_30_parallel_redeems_succeed_once |
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
