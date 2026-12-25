---
name: web-security-development
description: Use when adding or changing a web app or HTTP API route, auth or token code, cookies, CORS, security headers, uploads, or outbound URL calls, or writing security tests or schemathesis or ZAP scans. Not for designing threats, use threat-modeling; or for checking a running app from outside, use web-app-security-testing.
---

# Intent

Produce web changes where every defence the change relies on has a test in the project's suite that fails when the defence is removed.
When entries conflict or none applies, choose the reading that tests with a second identity or a rejected input over trusting a scanner, coverage, or a review.

# Steps

FLOW: LIST → TEST → FAIL → SCAN → REPORT ↺ TEST

LIST — List the threats in the diff: callers and object owners of each route, where each input goes, each outbound call, and each changed trust setting.
Done when each threat names the defence that stops it. Tests written before the list cover the code that was easy to test, not the threats.

TEST — Test each defence with a test named after it, using a second tenant, an admin, a bad token, or a hostile input.
Done when every threat on the list has a test and all tests pass. Missing tests here leave a defence that a later edit can remove in silence.

FAIL — Fail each new test once by disabling only its defence, run that test alone, then restore the defence.
Done when every new test failed without its defence and passes with it. A security test that never failed may pass on any code, as a happy-path test passed on all 16 removed defences.

SCAN — Scan with `ruff check --select S`, schemathesis with two peers, and any ZAP plan, then compare the findings with the main branch.
Done when every finding that the main branch lacks is fixed, turned into a test, or suppressed with a reason. Return to TEST for each finding a test can reproduce.

REPORT — Report each new test with its defence and the failing line from the FAIL run, and list every security test, scanner rule, or suppression changed.
Done when a reviewer can see each defence's red line and each weakened check. Without it, a removed or loosened test cannot be told apart from a fixed one.

# Reasoning Principles

TEST_AUTHORIZATION_FIRST — Test authorization before any other kind of vulnerability.
Broken access control is first in the OWASP Top 10 of 2025. Missing authorization rose to rank 4 in the CWE Top 25 of 2025. Bug bounty reports of access to other users' objects grew 29% in a year. The cost is fixtures with two tenants before the first test.

CALL_ROUTES_AS_OTHER_TENANT — Call every route that takes an object id as a user of another tenant, once for each verb it supports.
In 84 confirmed bounty cases, 41.7% changed another user's object rather than reading it. If you rely on scanners, they can miss this. In a seeded FastAPI service, ZAP, schemathesis, ruff, and semgrep all missed a removed owner check on update or delete. The cost is a test matrix that grows with the routes.

ASSERT_STATE_AFTER_REFUSAL — Assert that the object is unchanged after a refused write, as well as the refusal status.
A handler can return 404 after it has already applied the update. If you check only the status, the test passes anyway. The cost is a read of the stored state in the test.

ASSERT_LISTS_SHOW_OWN_ROWS — Assert that list and search routes return only the caller's rows, by comparing the exact ids.
schemathesis probes reads by id only, so lists need their own test. If you check only the length, you can miss a leak. A list route that dropped its owner filter passed a length check and every scanner. The cost is known seed data in the fixtures.

CALL_ADMIN_ROUTES_AS_USER — Call every admin route as a plain user and expect 403, in the same test that calls it as an admin.
User-to-admin access was 11.9% of confirmed bounty access bugs. If you trust scanners for this, a removed role check can pass: every scanner tried missed it. Following this costs nothing.

CHECK_AUTHZ_IN_HANDLER — Check authorization in the route handler or the data layer, not only in middleware.
A check in the handler or data layer still runs when middleware is skipped. If you check only in middleware, it can be bypassed: in Next.js, CVE-2025-29927 let one request header skip it, fixed in 14.2.25 and 15.2.3. The cost is the same check repeated per route, which a shared dependency keeps short.

RETURN_DECLARED_RESPONSE_MODEL — Return a declared response model from every route that returns user data, and assert the whole response body in its test.
Only an exact equality assertion on the body caught a leak of password fields. If you return the stored dict, as one FastAPI route did, fields leak, and a status assertion still passes. The cost is tests that change when a field is added on purpose.

FORBID_UNKNOWN_WRITE_FIELDS — Forbid unknown fields on every write model, such as `extra="forbid"` in Pydantic.
The setting also puts `additionalProperties: false` in the schema, which let schemathesis detect the flaw. If you allow unknown fields, a PATCH that accepts a `tenant` field can move an order to another tenant. The cost is a 422 for clients that send extra fields.

FIX_JWT_ALGORITHMS_IN_CODE — Fix the list of JWT algorithms in code, and never read it from the token header.
RFC 8725 and the PyJWT docs both warn about this. If you read the algorithm from the token header, an attacker can pick a weak one. Following this costs nothing for tokens from one issuer.

REQUIRE_AUD_EXP_SUB — Require the `aud`, `exp`, and `sub` claims when decoding a token, with `audience=` and `options={"require": [...]}` in PyJWT 2.15.
Only tests built for each case caught a disabled audience check or required claims, and no scanner did. If you turn off `verify_aud` to make a failing token work, as agents do, the audience goes unchecked. The cost is a separate decoder for tokens from another issuer.

TEST_EACH_TOKEN_REJECTION — Test one rejection for each token rule: wrong audience, missing expiry, expired, and unsigned.
Each removed token rule was caught only by the test written for it. If you have only one valid-token test, the suite passes with all four rules removed. The cost is four short tests that each build one bad token.

USE_PKCE_FOR_OAUTH — Use the authorization code flow with PKCE for every OAuth client, server-side web clients included.
PKCE is a one-time secret that ties the returned code to the client that asked for it. RFC 9700, the OAuth security best practice of January 2025, recommends PKCE for all clients and deprecates the implicit and password grants. Following this costs nothing with current OAuth libraries.

ASSERT_COOKIE_FLAGS — Assert `HttpOnly`, `Secure`, and `SameSite` on the session cookie in a login test.
Removed flags were caught only by the test. If you rely on ZAP, it can miss them. ZAP 2.17 never saw the cookie in the seeded service, because its generated login requests used wrong passwords. Following this costs nothing.

TEST_LOGIN_RATE_LIMIT — Test that login returns 429 after the allowed number of failures, even with the right password.
A removed limiter was caught only by this test. If you skip it, a refactor can remove the limiter silently. The cost is a reset of the limiter state between tests.

USE_NONCE_CSP — Use a nonce-based Content Security Policy (CSP) with `'strict-dynamic'`, or `default-src 'none'` for JSON-only APIs.
A nonce is a random value per response that marks the scripts the page may run. Django 6.0 has built-in CSP with nonces; helmet 8.3 keeps `'unsafe-inline'` for styles. If you use host allowlists, bypass is likely: 94.72% of 26,011 real policies in a study could be bypassed, mostly for this reason. The cost is a nonce on every inline script.

ASSERT_HEADERS_ON_ERRORS — Assert the security headers on an error response as well as a success response.
FastAPI 0.146 and Express 5.3 send no security headers by default. If you rely on ZAP, removed headers can pass: with CSP, nosniff, and HSTS removed, it flagged only the missing nosniff header. The cost is header values written into the test.

ASSERT_CORS_REFUSES_UNKNOWN — Assert that an unknown origin gets no `Access-Control-Allow-Origin` header, and that the app origin does.
Agents widen CORS to fix a browser error. If you rely on scanners, this can pass: a policy that accepted any origin with credentials passed every scanner tried. The cost is a list of allowed origins per environment.

ADD_CSRF_FOR_COOKIE_SESSIONS — Add CSRF protection when a FastAPI or Express app authenticates with cookies, and test that a cross-site POST gets 403.
CSRF (a forged request from another site that carries the user's cookie) is rank 3 in the CWE Top 25 of 2025. If you rely on framework defaults, FastAPI 0.146 and Express 5.3 accept such a POST, while Django 6.1 refused it. SameSite=Lax is not a complete defence. The cost is token handling in every form.

ALLOWLIST_OUTBOUND_URLS — Allowlist the targets of outbound calls built from user input, resolve the name, check every address, and connect to the checked address.
Only tests that sent private and non-https targets caught a removed webhook check in the seeded service. If you use a denylist, it misses encoded addresses, IPv6 forms, and DNS changes after the check. The cost is a custom HTTP transport.

CAP_UPLOAD_SIZE — Cap the size of every upload in the handler, and test that one byte over the cap gets 413.
Only a test that sends a file over the limit caught a removed cap. If you skip that test, someone can remove the cap and no test fails. Following this costs nothing.

KEEP_UPLOAD_BASE_NAME — Keep only the base name of the client's filename when storing an upload.
The base name holds no folder parts. If you keep the full name, a client filename with `../` becomes part of the stored path. Only a test that sent that name caught it. Following this costs nothing.

STRIP_IMAGE_METADATA — Strip the metadata from every uploaded image by re-encoding it before anyone else can fetch it, and test that the stored file has no GPS tag.
Phone photos carry the GPS position of where they were taken, and Sharp 0.35 drops it by default. If you call `withMetadata()`, `keepMetadata()`, or `keepExif()`, it is kept. Sharp's prebuilt binary cannot decode HEIC, so convert HEIC elsewhere or refuse it rather than storing the original. The cost is one re-encode per image.

SERVE_UPLOADS_AFTER_CLEAN_SCAN — Serve an upload to other users only after a malware scan has returned clean for it, and refuse it while the scan is pending or failed.
GuardDuty Malware Protection for S3 scans after the upload finishes, and sets the `GuardDutyMalwareScanStatus` tag only if tagging was on before the upload. If you serve any result but `NO_THREATS_FOUND`, you may serve `UNSUPPORTED`, `ACCESS_DENIED`, or `FAILED` files. This was read from the AWS documentation, not tested. The cost is a pending state and a delay before files are visible.

DECLARE_ALL_STATUS_CODES — Declare every status code a route returns, such as 401, 404, 422, and 429, in the OpenAPI schema.
The schema tells a scanner which statuses are expected. If you leave codes out, noise follows: on a correct build, schemathesis 4.32 reported 12 undocumented-status failures, so a team learns to ignore its output. The cost is a longer schema.

RUN_SCHEMATHESIS_WITH_PEERS — Run schemathesis with two users listed as `peers` under `[auth.wfc]` in `schemathesis.toml`.
With two peers, its `object_level_authorization` check found a removed read check in under 2 seconds, with no project-specific test. It probes only GET by id, so it does not replace the tenant matrix. If you give one token, the check never runs.

GIVE_ZAP_RULES_SPEC_TOKEN — Give ZAP a rule file with FAIL entries, the OpenAPI document, and a valid token.
The three inputs let ZAP fail CI and reach the API. If you run a plain ZAP baseline scan, every alert is WARN and it exits 2, so CI stays green. Without the API document and a token, its spider found only the root URL of an API. The cost is a plan and a rule file to maintain.

SUPPRESS_FALSE_ALARM_IN_RULES — Suppress a known scanner false alarm per rule in the scanner's rule file, with a reason.
ZAP 2.17 rule 40014, an XSS weakness in JSON, fired on 16 of 17 builds of a JSON API that had no such flaw. If you ignore the whole scan, you hide the real findings next to it. The cost is a review of suppressions after each scanner upgrade.

TREAT_COVERAGE_AS_SILENT — Treat line coverage as silent on security.
A defence-by-defence suite caught all 16 removed defences, because it added a second user and rejected input. If you trust line coverage, you can be misled: a happy-path suite reached 83% and caught none of the 16. Following this costs nothing.

PIN_FRAMEWORK_DEFAULTS — Pin the framework security defaults the app relies on with a test, and run it after every upgrade.
Defaults move: Django added CSP in 6.0, and Next.js changed its Server Action origin check in 16.1.7 after CVE-2026-27978. If you do not pin them, an upgrade can change a default without any test failing. The cost is tests to update when a default changes on purpose.

INSTALL_HTTPX2_FOR_TESTCLIENT — Install `httpx2` rather than `httpx` for Starlette's TestClient from Starlette 1.9.
Starlette 1.9 warns when TestClient runs on `httpx`. If you keep `httpx` under `filterwarnings = ["error"]`, the whole suite fails at collection. Following this costs nothing.

TURN_FINDING_INTO_TEST — Turn every scanner finding you can reproduce into a failing test before you fix it.
A test runs on every commit. If you rely on the scanner, it runs nightly at best, and a regression can return between runs. The cost is one test per finding.

TREAT_REVIEW_AS_CANDIDATES — Treat an LLM security review as a list of possible threats, never as evidence that code is safe.
On a realistic vulnerability set, code models scored 3.09% F1, which counts both missed flaws and false alarms. If you take working agent code as safe, you may be wrong. In 200 real feature tasks, over 80% of an agent's working solutions were vulnerable, and hints did not help. The cost is writing the tests that confirm each threat.

LEAVE_UNKNOWN_FLAWS_TO_HUMANS — Leave the search for unknown flaws to design review, penetration tests, and bug bounties.
This is a practitioner default, not a measured rule. If you rely on tests and scanners, unknown flaws can stay. Tests guard only known defences, and scanners found 2 of 16 removed defences in the seeded service. The cost is the price of outside testing.

# Output Shape

PUT_TESTS_IN_SECURITY_FOLDER — Put the security tests in `tests/security/`, one file per kind of threat, with each test named after the defence it guards.
This is a practitioner default. A named folder lets the suite run on every commit, and 29 such tests ran in under a second. It lets a reviewer see a deleted test. The cost is one more folder in the test tree.

KEEP_ROUTE_MATRIX_AS_DATA — Keep the route matrix as a parametrized list of method, path, and body, so a new route is one new line.
One list holds every route in one place. If you write the matrix as separate tests, it drifts when routes are added. The cost is an indirect test name per row.

```python
OBJECT_ROUTES = [("GET", "/orders/{id}", None), ("PATCH", "/orders/{id}", {"qty": 9}), ("DELETE", "/orders/{id}", None)]


@pytest.mark.parametrize(("method", "path", "body"), OBJECT_ROUTES)
def test_other_tenant_cannot_touch_order(client, method, path, body):
    response = client.request(method, path.format(id=ALICE_ORDER), headers=auth("bob"), json=body)
    assert response.status_code == 404
    assert ORDERS[ALICE_ORDER] == ORIGINAL_ALICE_ORDER
```

# Validation

CALL_ROUTES_AS_OTHER_TENANT_CHECK — Confirm every route with an object id appears in the matrix once per verb it supports.
ASSERT_STATE_AFTER_REFUSAL_CHECK — Confirm every refused-write test asserts the stored object is unchanged.
ASSERT_LISTS_SHOW_OWN_ROWS_CHECK — Confirm every list or search route has a test comparing the exact ids returned to each tenant.
RETURN_DECLARED_RESPONSE_MODEL_CHECK — Verify every route returning user data declares a response model and its test asserts the whole body.
REQUIRE_AUD_EXP_SUB_CHECK — Verify no token decode passes `verify_aud`, `verify_signature`, or `verify_exp` as false, or takes algorithms from the header.
ASSERT_CORS_REFUSES_UNKNOWN_CHECK — Confirm a test sends an unknown `Origin` and asserts no `Access-Control-Allow-Origin` header comes back.
ASSERT_HEADERS_ON_ERRORS_CHECK — Confirm the header test covers at least one error response.
STRIP_IMAGE_METADATA_CHECK — Confirm a test uploads a photo with a GPS tag and finds none in the stored file.
SERVE_UPLOADS_AFTER_CLEAN_SCAN_CHECK — Confirm a test finds an upload refused to other users until its scan result is clean.
FAIL_CHECK — Verify each new security test has a recorded failing run with only its defence disabled.
SCAN_CHECK — Confirm every scanner finding absent on the main branch is fixed, tested, or suppressed with a written reason.
TEST_WEAKENED_CHECK — Confirm no security test, assertion, scanner rule, or suppression was loosened in the same change as the code it guards without a stated reason.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
