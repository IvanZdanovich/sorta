# Limits of ZAP, schemathesis, and security reviews

ALL_STATUS_CODES_IN_OPENAPI_SCHEMA — Declare 401, 404, 422, and 429 too, because the schema tells a scanner what to expect.
Wrong: leave codes out. Noise follows.
Check: schemathesis reports no undocumented status.
Why: on a correct build, schemathesis 4.32 reported 12 such failures.

SCHEMATHESIS_TWO_PEERS_UNDER_AUTH_WFC — List two users as `peers` in `schemathesis.toml`; it probes only GET by id.
Wrong: give one token. The check never runs.
Check: the `object_level_authorization` check ran.
Why: With two peers, its `object_level_authorization` check found a removed read check in under 2 seconds, with no project-specific test.

ZAP_WITH_FAIL_RULES_OPENAPI_AND_TOKEN — They let ZAP fail CI and reach the API.
Wrong: run a plain baseline scan. Every alert is WARN, it exits 2, and it finds only the root URL of an API.
Check: the scan lists the API routes.

FALSE_ALARM_SUPPRESSED_PER_RULE_WITH_REASON — Use the scanner's rule file, and review it after each scanner upgrade.
Wrong: ignore the whole scan. You hide the real findings next to it.
Check: each suppression has a reason.
Why: ZAP 2.17 rule 40014 fired on 16 of 17 builds of a JSON API that had no such flaw.

LINE_COVERAGE_SAYS_NOTHING_ABOUT_SECURITY — Remove one defence at a time and see which test fails.
Wrong: trust line coverage. You can be misled.
Check: no report uses coverage as security evidence.
Why: a happy-path suite reached 83% and caught none of 16 removed defences. A suite with a second user and rejected input caught all.

FRAMEWORK_SECURITY_DEFAULT_PINNED_BY_TEST — Run the test after every upgrade, because defaults move.
Wrong: do not pin them. An upgrade can change a default without any test failing.
Check: each default the app relies on has a test.
Why: Django added CSP in 6.0, and Next.js changed its Server Action origin check in 16.1.7 after CVE-2026-27978.

HTTPX2_FOR_STARLETTE_1_9_TESTCLIENT — Starlette 1.9 warns when TestClient runs on `httpx`.
Wrong: keep `httpx` under `filterwarnings = ["error"]`. The whole suite fails at collection.
Check: the test requirements list `httpx2`.

SCANNER_FINDING_BECOMES_FAILING_TEST_BEFORE_FIX — Do it for each finding you can reproduce.
Wrong: rely on the scanner. It runs nightly at best, and a regression can return between runs.
Check: the test failed before the fix.

LLM_REVIEW_IS_THREAT_LIST_NOT_PROOF — Write a test that confirms each threat.
Wrong: take working agent code as safe. You may be wrong.
Check: no change is called safe because of a review.
Why: on a realistic vulnerability set, code models scored 3.09% F1. In 200 real feature tasks, over 80% of an agent's working solutions were vulnerable.

UNKNOWN_FLAWS_NEED_DESIGN_REVIEW_PENTEST_BOUNTY — Tests guard only known defences; this is a practitioner default.
Wrong: rely on tests and scanners. Unknown flaws can stay.
Check: the report says what was not searched.
Why: scanners found 2 of 16 removed defences in the seeded service.

TESTS_SECURITY_FOLDER_ONE_FILE_PER_THREAT — Name each test in `tests/security/` after the defence it guards; this is a practitioner default.
Wrong: spread them over the feature tests. Nobody notices when one is deleted.
Check: a reviewer can see each defence as a test name.
Why: 29 such tests ran in under a second.
