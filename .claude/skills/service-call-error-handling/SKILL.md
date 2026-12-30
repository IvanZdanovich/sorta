---
name: service-call-error-handling
description: Use when a service calls another service, API, queue, or database and needs timeouts, retries, backoff, idempotency keys, circuit breakers, or retry budgets, or when adding tenacity, stamina, p-retry, cockatiel, or opossum. Not for logs and metrics; use service-observability-setup.
---

# Intent

Produce service calls with a timeout from measured latency, retries only where they are safe, bounded so they cannot multiply an outage, and writes that can be repeated without doing the work twice.
When entries conflict or none applies, choose failing fast to the caller over retrying again.

# Reasoning Principles

CONNECT_AND_REQUEST_TIMEOUT_FROM_DOWNSTREAM_P99_9 — Pick a false-timeout rate, such as 0.1% for p99.9, and use that latency percentile, padded for slow clients.
Wrong: call without a timeout. A worker is held until the remote end gives up.
Check: every outbound call sets an explicit timeout.

RETRY_ONLY_READS_AND_IDEMPOTENT_WRITES — Treat a timed-out create as possibly done, because its side effect may already have happened.
Wrong: retry a payment without protection. You can charge twice.
Check: no non-idempotent write is retried without an idempotency key.

RETRY_ONLY_DIRECTLY_ABOVE_FAILING_DEPENDENCY — One layer of the call stack owns the retries.
Wrong: retry at every layer. Load multiplies: AWS shows three retries at each of five layers multiplying database load 243 times.
Check: a retried call is not also retried by its caller or by a client library underneath.

RETRY_BUDGET_10_PERCENT_PER_CLIENT — Use a budget or a token bucket.
Wrong: rely only on a per-request limit of three attempts. Load still triples during an outage.
Check: the client measures its retry ratio and stops at the limit.
Why: the SRE book shows a 10% budget limiting overload traffic to about 1.1 times normal instead of nearly 3 times.

IDEMPOTENCY_KEY_PER_OPERATION_FIRST_RESULT_STORED — Generate a V4 UUID per logical operation, not per attempt, and keep personal data out of it.
Wrong: make a new key for each attempt. The server sees two operations and creates two records.
Check: the same create sent twice makes one record and returns one result.
Why: Stripe saves the first response's status and body per key, rejects reuse with different parameters, and prunes keys after 24 hours.

IDEMPOTENCY_KEY_KEPT_LONGER_THAN_LAST_POSSIBLE_RETRY — Count queue backoff and manual replays from a dead-letter table, not only the client's own attempts.
Wrong: rely on a 24-hour key, as Stripe prunes them, under a job that retries for days. A late retry then charges again.
Check: the longest retry path is shorter than the key's lifetime, or the job looks up the result before it writes.

RETRY_DECORATOR_HAS_EXCEPTION_STOP_AND_WAIT — Or use stamina, whose defaults are bounded.
Wrong: write a bare `@retry`. Tenacity 9.2 retries forever, with no delay, on any exception, so one failure becomes a busy loop.
Check: no retry decorator is used without an exception filter and a stop condition.
Why: stamina 26.1 requires the exception type and stops after 10 attempts or 45 seconds with jittered backoff.

OVERLOADED_DO_NOT_RETRY_ERROR_RETURNED_UPWARD — Return it when the dependency is saturated or the retry budget is spent, so callers fail fast.
Wrong: return a plain failure. Each layer above adds its own retries to the overload.
Check: callers do not retry this error type.

INVALID_JOB_PAYLOAD_TO_DEAD_LETTER_TABLE_NO_THROW — Parse the payload at run time, write a bad one to the table, and return.
Wrong: throw on a parse error, or trust the type alone. The job is retried for days, or acts on bad data.
Check: a test enqueues an old-shape payload and finds one dead-letter row, no side effect, and no retry scheduled.
Why: graphile-worker 0.18 retries 25 times by default, about 95 hours of backoff, and its `permanentlyFailJobs` skips the running job. A task that was only typed sent an e-mail reading "Invalid Date" for an old payload.

TOTAL_DEADLINE_BY_ASYNCIO_TIMEOUT_OR_ABORTSIGNAL — Use `asyncio.timeout()` or `AbortSignal.timeout()` beside the client's own timeout, which limits each read only.
Wrong: rely on the client's timeout. A server sending one byte per second keeps a call alive.
Check: Run a call against a server that sends one byte per second and confirm it fails at the deadline.
Why: with `timeout=2`, such a call lasted 8 seconds in httpx 0.28 and requests 2.34; `asyncio.timeout(2)` ended it at 2.0 seconds.

CANCELLEDERROR_RERAISED_CATCH_EXCEPTION_NOT_BASEEXCEPTION — Timeouts and task groups work by cancelling the task, so reraise `asyncio.CancelledError`, and never use a bare `except`.
Wrong: swallow the cancel. The deadline vanishes without a trace: in the probe, the coroutine returned "finished" and `asyncio.timeout(1)` raised nothing. Shutdown then hangs on the same tasks.
Check: no `except BaseException`, bare `except`, or `except CancelledError` block ends without re-raising.

SIBLING_CALLS_ABORTED_WHEN_ONE_FAILS — Use a `TaskGroup` in Python, or a shared `AbortController` in Node.
Wrong: use `Promise.all` alone. The others keep running: in a Node 26 probe, two side effects completed after the handled rejection. Retrying the whole batch then repeats work that already happened.
Check: after one failure, no sibling finishes its side effect.
Why: `asyncio.TaskGroup` cancels the rest on the first error.

SIGNAL_ON_EVERY_NODE_FETCH_DEFAULT_WAITS_300S — Pass `signal: AbortSignal.timeout(ms)`; undici's `headersTimeout` and `bodyTimeout` default to 300 seconds.
Wrong: pass no signal. One hung upstream holds a request handler and its memory for five minutes.
Check: every `fetch` has a signal.

REMAINING_DEADLINE_PASSED_DOWNSTREAM — gRPC does it for you; over HTTP, pass a header and subtract elapsed time.
Wrong: each service sets its own 30-second timeout. Work continues after the caller gave up at 5 seconds.
Check: a call that cannot finish in the remaining time is skipped.

RETRY_AFTER_HEADER_REPLACES_SHORTER_BACKOFF — Read `Retry-After` on 429 and 503, as seconds or an HTTP date, and cap it at the caller's deadline.
Wrong: ignore the header. You retry into the overload and can get rate-limited for longer.
Check: a test covers both header formats.

BOUNDED_QUEUE_RETURNS_503_WITH_RETRY_AFTER_WHEN_FULL — Set the limit from measured capacity, and send `Retry-After`.
Wrong: leave a queue unbounded. Overload becomes minutes of latency for every request, and clients time out on work the server still finishes.
Check: every queue has a limit.

SIGTERM_FAILS_READINESS_KEEPS_SERVING_THEN_CLOSES — Kubernetes sends `SIGTERM` while load balancers still route to the pod, so add a `preStop` sleep or a delay.
Wrong: exit at once. In-flight requests drop as 502s.
Check: a deploy under load gives no 502.
Why: Node as PID 1 in a container has no default `SIGTERM` handler, so add one or use `--init`.

CIRCUIT_BREAKER_ON_FAILURE_RATE_WINDOW_WITH_HALF_OPEN — While open, return a fallback or the error from `OVERLOADED_DO_NOT_RETRY_ERROR_RETURNED_UPWARD`; half-open lets a few test calls through.
Wrong: count consecutive failures. The breaker flaps under partial outages. If you omit half-open, it never recovers on its own.
Check: a test sees the breaker open, half-open, and close.
Why: Resilience4j defaults to a 50% failure rate over a 100-call window.

# Output Shape

STAMINA_HTTPX_CALL_TIMEOUT_RETRY_KEY — The key is made once per operation, so every attempt carries the same one, as below.
Wrong: catch `httpx.HTTPError` and retry. That also repeats a 400, which never gets better.
Check: each outbound call has a timeout, a bounded retry, and a key where it writes.

```python
import uuid

import httpx
import stamina


@stamina.retry(on=(httpx.ConnectError, httpx.ReadTimeout), attempts=3, timeout=10.0)
def post_charge(client: httpx.Client, payload: dict, key: str) -> dict:
    response = client.post("/charges", json=payload, headers={"Idempotency-Key": key}, timeout=2.0)
    response.raise_for_status()
    return response.json()


charge = post_charge(client, payload, key=str(uuid.uuid4()))
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
