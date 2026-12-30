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

# References

| Situation                                                       | File                                                              |
| --------------------------------------------------------------- | ----------------------------------------------------------------- |
| The change decodes tokens, logs users in, or uses OAuth         | `references/token-rejection-pkce-cookie-and-login-limit-tests.md` |
| The app sends pages or sets cookies                             | `references/content-security-policy-headers-and-csrf-tests.md`    |
| The app stores files from users                                 | `references/file-upload-size-name-and-image-metadata-tests.md`    |
| Setting up ZAP or schemathesis, or judging a review or coverage | `references/zap-schemathesis-and-security-review-limits.md`       |

# Reasoning Principles

AUTHORIZATION_TESTED_FIRST_WITH_TWO_TENANTS — Broken access control is first in the OWASP Top 10 of 2025.
Wrong: start with XSS and headers. The route that shows another customer's orders stays untested.
Check: the first security test uses two tenants.
Why: Missing authorization rose to rank 4 in the CWE Top 25 of 2025. Bug bounty reports of access to other users' objects grew 29% in a year.

EVERY_ID_ROUTE_CALLED_AS_OTHER_TENANT_PER_VERB — Do it once for each verb the route supports.
Wrong: rely on scanners. They can miss this.
Check: every route with an object id appears in the matrix once per verb it supports.
Why: in 84 confirmed bounty cases, 41.7% changed another user's object. ZAP, schemathesis, ruff, and semgrep all missed a removed owner check on update or delete.

OBJECT_UNCHANGED_ASSERTED_AFTER_REFUSED_WRITE — Read the stored state in the test, as well as the refusal status.
Wrong: check only the status. The test passes anyway.
Check: every refused-write test asserts the stored object is unchanged.
Why: A handler can return 404 after it has already applied the update.

LIST_AND_SEARCH_COMPARED_BY_EXACT_IDS_PER_CALLER — schemathesis probes reads by id only, so lists need their own test.
Wrong: check only the length. You can miss a leak. A list route that dropped its owner filter passed a length check and every scanner.
Check: every list or search route has a test comparing the exact ids returned to each tenant.

ADMIN_ROUTE_CALLED_AS_USER_EXPECTS_403 — Put it in the same test that calls it as an admin.
Wrong: trust scanners for this. A removed role check can pass: every scanner tried missed it.
Check: every admin route has both calls.
Why: user-to-admin access was 11.9% of confirmed bounty access bugs.

AUTHZ_IN_HANDLER_OR_DATA_LAYER_NOT_ONLY_MIDDLEWARE — A shared dependency keeps the repeated check short.
Wrong: check only in middleware. It can be bypassed.
Check: the route refuses with the middleware off.
Why: in Next.js, CVE-2025-29927 let one request header skip middleware, fixed in 14.2.25 and 15.2.3.

NEXTJS_SERVER_ACTION_CHECKS_USER_AND_OWNER_INSIDE — The Next.js docs say each `"use server"` function can be reached by a direct POST request.
Wrong: rely on the login redirect of the page that shows the button. That redirect only decides what is drawn, so a direct call still runs.
Check: each Server Action reads the session and checks the object's owner before it changes data.

RESPONSE_MODEL_DECLARED_AND_WHOLE_BODY_ASSERTED — Do it on every route that returns user data.
Wrong: return the stored dict, as one FastAPI route did. Fields leak, and a status assertion still passes.
Check: every route returning user data declares a response model and its test asserts the whole body.

UNKNOWN_WRITE_FIELDS_FORBIDDEN — Set `extra="forbid"` in Pydantic; it also lets schemathesis detect the flaw.
Wrong: allow unknown fields. A PATCH that accepts a `tenant` field can move an order to another tenant.
Check: an unknown field gets 422.
Why: The setting also puts `additionalProperties: false` in the schema, which let schemathesis detect the flaw.

JWT_ALGORITHMS_FIXED_IN_CODE_NOT_FROM_HEADER — RFC 8725 and the PyJWT docs both warn about this.
Wrong: read the algorithm from the token header. An attacker can pick a weak one.
Check: the decode call passes a constant list.

JWT_AUD_EXP_SUB_REQUIRED_ON_DECODE — Pass `audience=` and `options={"require": [...]}` in PyJWT 2.15.
Wrong: turn off `verify_aud` to make a failing token work, as agents do. The audience goes unchecked.
Check: no token decode passes `verify_aud`, `verify_signature`, or `verify_exp` as false, or takes algorithms from the header.

UNKNOWN_ORIGIN_GETS_NO_ALLOW_ORIGIN_HEADER — Assert too that the app origin does get `Access-Control-Allow-Origin`.
Wrong: accept any origin with credentials to fix a browser error. Every scanner tried passed that policy.
Check: a test sends an unknown `Origin` and asserts no `Access-Control-Allow-Origin` header comes back.

OUTBOUND_URL_ALLOWLISTED_AND_CHECKED_ADDRESS_USED — Resolve the name, check every address, and connect to the checked address.
Wrong: use a denylist. It misses encoded addresses, IPv6 forms, and DNS changes after the check.
Check: tests send private and non-https targets.

# Output Shape

ROUTE_MATRIX_PARAMETRIZED_LIST — A new route is then one new line, as below.
Wrong: write the matrix as separate tests. It drifts when routes are added.
Check: every id route is a row.

```python
OBJECT_ROUTES = [("GET", "/orders/{id}", None), ("PATCH", "/orders/{id}", {"qty": 9}), ("DELETE", "/orders/{id}", None)]


@pytest.mark.parametrize(("method", "path", "body"), OBJECT_ROUTES)
def test_other_tenant_cannot_touch_order(client, method, path, body):
    response = client.request(method, path.format(id=ALICE_ORDER), headers=auth("bob"), json=body)
    assert response.status_code == 404
    assert ORDERS[ALICE_ORDER] == ORIGINAL_ALICE_ORDER
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
FAIL_CHECK — Verify each new security test has a recorded failing run with only its defence disabled.
SCAN_CHECK — Confirm every scanner finding absent on the main branch is fixed, tested, or suppressed with a written reason.
TEST_WEAKENED_CHECK — Confirm no security test, assertion, scanner rule, or suppression was loosened in the same change as the code it guards without a stated reason.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
