---
name: http-api-design
description: Use when designing or changing an HTTP JSON API - methods, URLs, status codes, error responses, pagination, OpenAPI contracts, versioning, or deprecating endpoints and fields. Not for endpoint speed; use backend-api-performance.
---

# Intent

Produce HTTP APIs whose methods and status codes mean what RFC 9110 says, whose errors follow RFC 9457, whose lists paginate stably, and whose changes reach clients without breaking them.
When entries conflict or none applies, choose what an existing standard specifies over a house convention.

# Reasoning Principles

USE_IDEMPOTENT_UPDATE_METHODS — Use PUT for full replacement and DELETE for removal, and make POST creations idempotent with an `Idempotency-Key` header.
RFC 9110 lets clients and proxies retry idempotent requests automatically, but not POST or PATCH. If a POST without a key is retried, it creates a duplicate. The cost is storing keys and first results.

RETURN_PROBLEM_DETAILS — Return errors as `application/problem+json` with the real HTTP status code.
RFC 9457 defines `type`, `title`, `status`, `detail`, and `instance`, and clients ignore unknown extension members. If you return 200 with an `error` field, you defeat retries, caches, and monitoring that read the status. The cost is a shared error handler.

GIVE_ERRORS_STABLE_TYPES — Give each error kind a stable `type` URI, such as `https://api.example.com/problems/insufficient-funds`, that clients can branch on.
RFC 9457 makes `type` the primary identifier, while `title` and `detail` are for people and may change. If clients parse message text, they break when it is reworded. The cost is documenting each type.

PAGINATE_WITH_OPAQUE_CURSORS — Paginate collections with an opaque cursor that encodes the last row's sort key, rather than page numbers and offsets.
In a PostgreSQL probe, the keyset query took 0.02 ms and `OFFSET 1900000` took 148 ms. If you use offset pages, rows are skipped or repeated when items are inserted between requests. This is a default where users need page-number jumps. The cost is losing random page access.

DESCRIBE_CONTRACT_IN_OPENAPI — Describe the API in OpenAPI 3.2 and forbid unknown properties on write models.
OpenAPI 3.2.1 is the current version, and `additionalProperties: false` lets property-based tests find mass assignment. The document checks nothing at run time, so make the server reject unknown properties too. If you allow them, clients can send fields they should not set. The cost is keeping the document in sync, best by generating it from code.

ANNOUNCE_DEPRECATION_HEADERS — Announce deprecation with a `Deprecation: @<unix-seconds>` header, a `Link` with `rel="deprecation"`, and a `Sunset` date.
RFC 9745 standardizes the header, and RFC 8594's `Sunset` must not be earlier than the deprecation date. Clients and gateways can then detect deprecated calls automatically. The cost is tracking dates per endpoint.

ADD_FIELDS_NEVER_REMOVE — Add new fields and endpoints freely, and remove or change the type of a field only in a new version after deprecation.
This is practitioner consensus. If you remove a field, clients that read it break at once, and a changed type breaks parsers silently. The cost is carrying old fields until the sunset date.

SEND_LARGE_IDS_AS_STRINGS — Send 64-bit integer ids and other integers above 2^53 as JSON strings.
JavaScript parses every JSON number as a double. If you send a number, Snowflake-style and `BIGINT` ids pass tests with small values and break in production. In a probe, Pydantic 2.14 emitted `"id":9007199254740993`, and Node's `JSON.parse` read 9007199254740992, a different record. The cost is a string type in the contract.

SEND_TIMESTAMPS_WITH_OFFSETS — Send every timestamp in RFC 3339 with an offset or `Z`, such as `2026-01-15T10:00:00Z`.
Make datetimes timezone-aware in the model, and reject naive input. If you send a naive `datetime`, Pydantic serializes it with no zone, such as `"2026-01-15T10:00:00"`. Node in New York parsed that as local time, 15:00 UTC, five hours off from the server's meaning. The cost is aware datetimes throughout the code.

APPLY_ONLY_SENT_PATCH_FIELDS — Apply only the fields the client sent in a PATCH, such as with Pydantic's `model_dump(exclude_unset=True)`, so an absent field differs from `null`.
In the probe, `exclude_unset` turned `{}` into `{}` and kept the explicit null. If you apply a plain dump, you wipe every field the client left out, because `{"nickname": null}` and `{}` both become `{'nickname': None, 'bio': None}`. The cost is merge logic per resource.

ADD_UNIQUE_TIEBREAKER_TO_CURSORS — Add a unique column, such as `id`, as the last sort key of every cursor, and compare the pair in the next page's filter.
In a probe with six rows sharing one `created_at`, sorting and filtering on `(created_at, id)` returned all 12 rows. If you page on `created_at` alone, rows tied at the page edge are skipped: four at a time returned 10 of 12. The cost is a composite index.

RETURN_ETAGS_FOR_UPDATES — Return an `ETag` on reads and accept updates only with a matching `If-Match`, answering 412 otherwise.
A version-based ETag makes a stale save fail, so that client can reload and merge; return 428 when a needed `If-Match` is missing. If you accept saves without a precondition, a second client who read version 1 silently erases the first save. The cost is a version column.

SEND_MONEY_AS_MINOR_UNITS — Send money as integer minor units or a decimal string, with a currency code, never a JSON float.
Pydantic serializes `Decimal` as an exact string such as `"10.10"`. Minor units differ, such as 0 for JPY and 3 for KWD, so name the currency. If you send floats, totals drift by a cent, because `0.1 + 0.2` is `0.30000000000000004`. The cost is formatting on the client.

RETURN_202_FOR_LONG_OPERATIONS — Return 202 Accepted with a `Location` to a status resource for work that may take longer than the request deadline.
The status resource reports progress and the result URL, and idempotency keys let a retry find the same job. If you hold a request open for a 90-second export, it hits proxy and client timeouts, and the client retries work that is still running. The cost is a job table.

DOCUMENT_ENUMS_AS_EXTENSIBLE — Document that clients must accept unknown enum values, and treat adding a value to a response enum as a change to announce.
Exhaustive generated clients, such as some openapi-generator targets, throw on unknown values, so mark extensible enums in the spec. If you add `"refunded"` to `status` without notice, old mobile apps that cannot be updated break. This is practitioner consensus. The cost is a default branch in clients.

# Output Shape

RETURN_ERROR_LIKE_EXAMPLE — Return an error body as below, with the HTTP status matching `status`.
The `type` is stable for code, `detail` explains this case, and extension members carry data. The cost is one schema for all errors.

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

USE_GET_FOR_READS_ONLY_CHECK — Confirm no GET, HEAD, or OPTIONS handler changes state.
RETURN_PROBLEM_DETAILS_CHECK — Confirm every error response uses `application/problem+json` and a non-2xx status.
PAGINATE_WITH_OPAQUE_CURSORS_CHECK — Confirm list endpoints over growing data paginate by cursor.
ADD_FIELDS_NEVER_REMOVE_CHECK — Confirm no field was removed or retyped in the current version without a deprecation period.
SEND_LARGE_IDS_AS_STRINGS_CHECK — Confirm no response field holding a 64-bit id has an integer type in the OpenAPI document.
SEND_TIMESTAMPS_WITH_OFFSETS_CHECK — Confirm every date-time in sample responses ends in `Z` or an offset.
ADD_UNIQUE_TIEBREAKER_TO_CURSORS_CHECK — Confirm every cursor query orders by a unique column last.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
