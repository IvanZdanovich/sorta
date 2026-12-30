---
name: http-api-design
description: Use when designing or changing an HTTP JSON API - methods, URLs, status codes, error responses, pagination, OpenAPI contracts, versioning, or deprecating endpoints and fields. Not for endpoint speed; use backend-api-performance.
---

# Intent

Produce HTTP APIs whose methods and status codes mean what RFC 9110 says, whose errors follow RFC 9457, whose lists paginate stably, and whose changes reach clients without breaking them.
When entries conflict or none applies, choose what an existing standard specifies over a house convention.

# Reasoning Principles

PUT_REPLACES_DELETE_REMOVES_POST_HAS_IDEMPOTENCY_KEY — RFC 9110 lets clients retry idempotent requests automatically; give POST an `Idempotency-Key`, and store the key with its first result.
Wrong: a POST without a key is retried. It creates a duplicate.
Check: the same POST sent twice creates one record.

IDEMPOTENCY_KEY_ROW_INSERTED_UNDER_UNIQUE_KEY_BEFORE_WORK — Scope the key to the caller; the insert that fails tells the second request that the first exists.
Wrong: search for the key, then do the work. Two retries that arrive together both find nothing, and both create the record.
Check: a test sends the same POST twice at the same time and finds one record.

REUSED_KEY_OTHER_BODY_422_FIRST_STILL_RUNNING_409 — Store a hash of the body beside the key; the IETF `Idempotency-Key` draft names both codes.
Wrong: replay the stored response for any body. A client that reuses a key by mistake is told that its new order succeeded.
Check: tests cover the same key with another body, and with a first request still running.

ERROR_AS_PROBLEM_JSON_WITH_REAL_STATUS — RFC 9457's `application/problem+json` has `type`, `title`, `status`, `detail`, and `instance`; clients ignore unknown members.
Wrong: return 200 with an `error` field. You defeat retries, caches, and monitoring that read the status.
Check: every error response uses `application/problem+json` and a non-2xx status.

ERROR_TYPE_URI_STABLE_FOR_CLIENT_BRANCHING — Use one like `https://api.example.com/problems/insufficient-funds`; `title` and `detail` are for people and may change.
Wrong: let clients parse message text. They break when it is reworded.
Check: each error kind has a documented `type`.
Why: RFC 9457 makes `type` the primary identifier, while `title` and `detail` are for people and may change.

OPAQUE_CURSOR_PAGINATION_NOT_PAGE_NUMBER_OFFSET — The cursor encodes the last row's sort key; use offsets only where users need page-number jumps.
Wrong: use offset pages. Rows are skipped or repeated when items are inserted between requests.
Check: list endpoints over growing data paginate by cursor.
Why: In a PostgreSQL probe, the keyset query took 0.02 ms and `OFFSET 1900000` took 148 ms.

OPENAPI_3_2_ADDITIONALPROPERTIES_FALSE_AND_SERVER_REJECTS — Forbid unknown properties on write models, and make the server reject them too, because the document checks nothing.
Wrong: allow them. Clients can send fields they should not set.
Check: a write with an unknown property is refused.
Why: OpenAPI 3.2.1 is the current version. `additionalProperties: false` lets property-based tests find mass assignment.

DEPRECATION_LINK_AND_SUNSET_HEADERS — Send `Deprecation: @<unix-seconds>`, a `Link` with `rel="deprecation"`, and a `Sunset` date that is not earlier.
Wrong: announce it only in the docs. Clients and gateways cannot detect a deprecated call, and the shutdown surprises them.
Check: each deprecated endpoint sends all three.
Why: RFC 9745 standardizes the header, and RFC 8594 defines `Sunset`.

FIELDS_ADDED_FREELY_REMOVED_ONLY_IN_NEW_VERSION — Change a type or remove a field only after deprecation; this is practitioner consensus.
Wrong: remove a field. Clients that read it break at once, and a changed type breaks parsers silently.
Check: no field was removed or retyped in the current version without a deprecation period.

INT64_IDS_AS_JSON_STRINGS — This covers every integer above 2^53, because JavaScript parses each JSON number as a double.
Wrong: send a number. Snowflake-style and `BIGINT` ids pass tests with small values and break in production. In a probe, Pydantic 2.14 emitted `"id":9007199254740993`, and Node's `JSON.parse` read 9007199254740992, a different record.
Check: no response field holding a 64-bit id has an integer type in the OpenAPI document.

TIMESTAMPS_RFC_3339_WITH_Z_OR_OFFSET — Write `2026-01-15T10:00:00Z`, make datetimes timezone-aware in the model, and reject naive input.
Wrong: send a naive `datetime`. Pydantic serializes it with no zone, such as `"2026-01-15T10:00:00"`. Node in New York parsed that as local time, 15:00 UTC, five hours off from the server's meaning.
Check: every date-time in sample responses ends in `Z` or an offset.

PATCH_APPLIES_ONLY_SENT_FIELDS_NULL_DIFFERS_FROM_ABSENT — Use Pydantic's `model_dump(exclude_unset=True)`.
Wrong: apply a plain dump. You wipe every field the client left out, because `{"nickname": null}` and `{}` both become `{'nickname': None, 'bio': None}`.
Check: a PATCH with `{}` changes nothing, and an explicit null clears its field.

CURSOR_LAST_SORT_KEY_IS_UNIQUE_ID — Filter on the pair `(created_at, id)`, with a composite index.
Wrong: page on `created_at` alone. Rows tied at the page edge are skipped: four at a time returned 10 of 12.
Check: every cursor query orders by a unique column last.

ETAG_ON_READ_IF_MATCH_ON_UPDATE_412_AND_428 — Answer 412 on a stale `ETag`, and 428 when a needed `If-Match` is missing.
Wrong: accept saves without a precondition. A second client who read version 1 silently erases the first save.
Check: a save with an old version is refused.

MONEY_AS_MINOR_UNITS_OR_DECIMAL_STRING_PLUS_CURRENCY — Name the currency, since minor units differ: 0 decimals for JPY and 3 for KWD.
Wrong: send floats. Totals drift by a cent, because `0.1 + 0.2` is `0.30000000000000004`.
Check: no money field is a JSON float.
Why: Pydantic serializes `Decimal` as an exact string such as `"10.10"`.

LONG_OPERATION_202_WITH_LOCATION_OF_STATUS_RESOURCE — Send a `Location` for work that may pass the request deadline; idempotency keys let a retry find the same job.
Wrong: hold a request open for a 90-second export. It hits proxy and client timeouts, and the client retries work that is still running.
Check: the status resource reports progress and the result URL.

RESPONSE_ENUMS_MARKED_EXTENSIBLE — Clients must accept unknown values, and a new value is announced; this is practitioner consensus.
Wrong: add `"refunded"` to `status` without notice. Old mobile apps that cannot be updated break.
Check: each response enum says so in the spec.
Why: This is practitioner consensus.

# Output Shape

PROBLEM_JSON_BODY_EXAMPLE_409 — `type` is stable for code, `detail` explains this case, and extension members carry data, as below.
Wrong: invent one error shape per endpoint. Each client needs a parser for each of them.
Check: the HTTP status equals `status` in the body.

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/insufficient-funds",
  "title": "Insufficient funds",
  "status": 409,
  "detail": "Balance 30.00 EUR is less than the 50.00 EUR charge.",
  "instance": "/payments/req-7f3a",
  "balance": "30.00"
}
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
USE_GET_FOR_READS_ONLY_CHECK — Confirm no GET, HEAD, or OPTIONS handler changes state.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
