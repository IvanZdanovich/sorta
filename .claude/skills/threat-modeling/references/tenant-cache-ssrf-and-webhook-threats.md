# Tenant, cache, SSRF, and webhook threats

SUPPORT_AND_ADMIN_TOOLS_ARE_ACTORS — Require a reason, an audit entry, and a record that the customer can see.
Wrong: skip them because they sit behind single sign-on. One staff account then opens every tenant.
Check: impersonation has all three.
Why: this is practitioner consensus with no published measurement.

CACHE_KEY_AND_SEARCH_FILTER_HOLD_TENANT_AND_USER — Hit rates across tenants fall, and that is fine.
Wrong: use a key such as GET:path?query. It serves one tenant's answer to the next caller.
Check: each key and filter names both.
Why: this is practitioner consensus with no published measurement, and all three analyst runs flagged it.

SSRF_TO_INTERNAL_AND_METADATA_FOR_EVERY_URL_FETCHER — Previews, imports, and image fetchers all fetch for the attacker.
Wrong: list only the import feature. A link preview reaches the cloud metadata endpoint in the same way.
Check: each fetcher has this threat.
Why: AWS IMDSv1 answers a plain GET. IMDSv2 needs a PUT token, rejects a PUT with X-Forwarded-For, and starts with a hop limit of 1.

FETCH_CONNECTS_TO_VALIDATED_IP_REDIRECTS_RECHECKED — Pin the connection to the address you checked.
Wrong: check the name, then let the client look it up again. DNS rebinding or a redirect reaches an internal service.
Check: every URL fetcher connects to the checked address and has a test with decimal, redirect, and rebinding addresses.
Why: on Python 3.11 to 3.14, pinning let through 0 of 12 bypass forms, no check 11, a text blocklist 5, and a second lookup with unchecked redirects 3.

WEBHOOK_FORGEABLE_REPLAYABLE_DUPLICATED_UNTIL_CHECKED — Check the signature, the timestamp window, and the event id.
Wrong: rely on the SDK alone. Duplicates get through.
Check: each handler checks all three.
Why: Stripe retries undelivered events for up to three days and sometimes sends one twice. stripe-python 16.0.0 rejects timestamps older than 300 seconds, yet a twice-sent event ran the handler twice.

WEBHOOK_SIGNATURE_OVER_RAW_BYTES_BEFORE_PARSE — Stripe signs the exact bytes, so read the raw body first.
Wrong: parse first. Re-dumped JSON can fail the check, and teams are tempted to skip it. In stripe-python 16.0.0 it failed in 2 of 3 forms, passing only when whitespace and escapes happened to match.
Check: every webhook handler has tests for a forged, stale, and duplicate event, run against the installed library.

EVENT_ID_IN_DATABASE_UNIQUE_KEY_NOT_MEMORY — A unique key is shared by every process; write it in the same transaction.
Wrong: keep ids in memory. A second process fulfils the same event again, 3 of 3 times. In the agent trial, 3 of 3 webhook handlers kept ids in a set.
Check: a second process refuses the same event.

HANDLER_TESTED_WITH_INSTALLED_SDK_FOUR_EVENTS — Send a valid, a forged, a stale, and a duplicate event.
Wrong: trust generated code. It can break.
Check: each generated handler has the four tests.
Why: 3 of 3 agent handlers called `.get` on the Stripe event. It worked on stripe-python 11.6.0 and raised AttributeError on 16.0.0.
