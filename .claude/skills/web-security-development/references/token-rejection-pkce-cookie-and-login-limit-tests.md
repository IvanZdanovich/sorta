# Token rejection, PKCE, cookie, and login limit tests

ONE_REJECTION_TEST_PER_TOKEN_RULE — Cover a wrong audience, a missing expiry, an expired token, and an unsigned one.
Wrong: have only one valid-token test. The suite passes with all four rules removed.
Check: the four tests exist.

AUTH_CODE_WITH_PKCE_FOR_EVERY_OAUTH_CLIENT — Server-side web clients need it too; RFC 9700 deprecates the implicit and password grants.
Wrong: skip PKCE because the client has a secret. A stolen code can then be used by another client.
Check: each authorize request carries a code challenge.
Why: RFC 9700, the OAuth security best practice of January 2025, recommends PKCE for all clients and deprecates the implicit and password grants.

SESSION_COOKIE_HTTPONLY_SECURE_SAMESITE_ASSERTED — Check all three in a login test.
Wrong: rely on ZAP. It can miss them.
Check: the test reads the `Set-Cookie` header.
Why: ZAP 2.17 never saw the cookie in the seeded service, because its generated login requests used wrong passwords.

LOGIN_429_AFTER_LIMIT_EVEN_WITH_RIGHT_PASSWORD — Reset the limiter state between tests.
Wrong: skip it. A refactor can remove the limiter silently.
Check: the test sends the right password last.
