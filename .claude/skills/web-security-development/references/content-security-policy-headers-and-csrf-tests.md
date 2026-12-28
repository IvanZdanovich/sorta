# Content Security Policy, headers, and CSRF tests

NONCE_CSP_WITH_STRICT_DYNAMIC_OR_NONE_FOR_JSON_API — A nonce is a random value per response; use `default-src 'none'` for a JSON-only API.
Wrong: use host allowlists. Bypass is likely.
Check: no policy lists hosts for scripts.
Why: 94.72% of 26,011 real policies in a study could be bypassed, mostly because of host allowlists. Django 6.0 has built-in nonces; helmet 8.3 keeps `'unsafe-inline'` for styles.

SECURITY_HEADERS_ASSERTED_ON_ERROR_RESPONSE — Check a success response too; FastAPI 0.146 and Express 5.3 send none by default.
Wrong: rely on ZAP. Removed headers can pass: with CSP, nosniff, and HSTS removed, it flagged only the missing nosniff header.
Check: the header test covers at least one error response.

COOKIE_APP_CROSS_SITE_POST_GETS_403 — FastAPI and Express need CSRF protection added; SameSite=Lax is not a complete defence.
Wrong: rely on the framework. FastAPI 0.146 and Express 5.3 accept such a POST, while Django 6.1 refuses it.
Check: a test sends such a POST.
Why: CSRF (a forged request from another site that carries the user's cookie) is rank 3 in the CWE Top 25 of 2025.
