---
name: service-call-error-handling
description: Use when a service calls another service, API, queue, or database and needs timeouts, retries, backoff, idempotency keys, circuit breakers, or retry budgets, or when adding tenacity, stamina, p-retry, cockatiel, or opossum. Not for logs and metrics; use service-observability-setup.
---

# Intent

Produce service calls with a timeout from measured latency, retries only where they are safe, bounded so they cannot multiply an outage, and writes that can be repeated without doing the work twice.
When entries conflict or none applies, choose failing fast to the caller over retrying again.

# Reasoning Principles

SET_TIMEOUTS_FROM_LATENCY — Set connect and request timeouts on every remote call from the downstream's latency at the percentile you accept as false timeouts, such as p99.9.
AWS's guidance picks a false-timeout rate such as 0.1% and uses the matching percentile, with padding for slow clients. If you call without a timeout, a worker is held until the remote end gives up. The cost is measuring the downstream's latency.

RETRY_ONLY_SAFE_OPERATIONS — Retry reads and idempotent writes only, and treat a timed-out create as possibly done.
A timeout means the side effect may already have happened. AWS lists read-only APIs as safe and creation APIs as needing idempotency first. If you retry a payment without protection, you can charge twice. The cost is classifying each call.

RETRY_AT_ONE_LAYER — Retry at one layer of the call stack only, the one directly above the failing dependency.
Google's SRE book retries only at the layer immediately above the one that rejected. If you retry at every layer, load multiplies: AWS shows three retries at each of five layers multiplying database load 243 times. The cost is deciding which layer owns retries.

CAP_RETRIES_WITH_BUDGET — Cap retries per client with a budget, such as retries at most 10% of requests, or a token bucket.
The SRE book shows a 10% budget limiting overload traffic to about 1.1 times normal instead of nearly 3 times. If you rely only on a per-request limit of three attempts, load still triples during an outage. The cost is tracking the retry ratio.

SEND_IDEMPOTENCY_KEYS — Send a unique idempotency key with every create that may be retried, and store the first result on the server to return for repeats.
Stripe saves the first response's status and body per key and returns it to retries, rejects reuse with different parameters, and prunes keys after 24 hours. Generate a V4 UUID per logical operation, not per attempt, and keep personal data out of it. The cost is a key store on the server.

CONFIGURE_RETRIES_EXPLICITLY — Configure every retry decorator with an exception filter, a stop condition, and a wait strategy, or use stamina, whose defaults are bounded.
stamina 26.1 requires the exception type and stops after 10 attempts or 45 seconds with jittered backoff. If you write a bare `@retry`, tenacity 9.2 retries forever, with no delay, on any exception, so one failure becomes a busy loop. The cost is a few arguments.

RETURN_DO_NOT_RETRY_ERRORS — Return an explicit "overloaded, do not retry" error upward when the dependency is saturated or the retry budget is spent.
Google's SRE book uses such an error to stop each layer above from adding its own retries. Callers then fail fast instead of piling on. The cost is a distinct error type in the API.

DEAD_LETTER_INVALID_PAYLOADS — Dead-letter a job whose payload fails its run-time parse: write it to a dead-letter table and return without throwing.
If you throw on a parse error, it is retried: graphile-worker 0.18 retries 25 times by default, about 95 hours of backoff. Its `permanentlyFailJobs` skips the running job. If a task is only typed, it can act on bad data: one sent an e-mail reading "Invalid Date" for an old payload. The cost is a dead-letter table to watch.

WRAP_CALLS_IN_TOTAL_DEADLINE — Wrap each remote call in a total deadline, such as `asyncio.timeout()` or `AbortSignal.timeout()`, beside the client's own timeout.
Client timeouts in httpx and requests limit each read, not the whole request. If you rely on them, a server sending one byte per second keeps a call alive. With `timeout=2`, it lasted 8 seconds in httpx 0.28 and requests 2.34; `asyncio.timeout(2)` ended it at 2.0 seconds. The cost is one wrapper per call site.

RERAISE_CANCELLATION — Reraise `asyncio.CancelledError` from every handler that catches it, and catch `Exception` rather than `BaseException` or a bare `except`.
Timeouts and task groups work by cancelling the task. If you swallow the cancel, the deadline vanishes without a trace: in the probe, the coroutine returned "finished" and `asyncio.timeout(1)` raised nothing. Shutdown then hangs on the same tasks. Following this costs nothing.

ABORT_SIBLINGS_ON_FAILURE — Abort sibling calls when one fails, with a shared `AbortController` in Node or a `TaskGroup` in Python.
`asyncio.TaskGroup` cancels the rest on the first error. If you use `Promise.all` alone, the others keep running: in a Node 26 probe, two side effects completed after the handled rejection. Retrying the whole batch then repeats work that already happened. The cost is passing a signal into each call.

PASS_ABORT_SIGNAL_TO_FETCH — Pass `signal: AbortSignal.timeout(ms)` to every Node `fetch`, which otherwise waits up to 300 seconds.
Node's `fetch` runs on undici, whose `headersTimeout` and `bodyTimeout` default to 300 seconds. If you pass no signal, one hung upstream holds a request handler and its memory for five minutes. Following this costs one option per call.

PROPAGATE_REMAINING_DEADLINE — Propagate the remaining time budget to downstream calls, and skip calls that cannot finish in it.
gRPC propagates deadlines for this reason; over HTTP, pass a header with the deadline and subtract elapsed time. If each service sets its own 30-second timeout, work continues after the caller gave up at 5 seconds. The cost is reading and passing the deadline at each hop.

HONOR_RETRY_AFTER — Honor the `Retry-After` header on 429 and 503 responses, using it in place of the computed backoff when longer.
A server that names its recovery time knows its load better than the client's jitter formula. Cap the wait at the caller's deadline. If you ignore the header, you retry into the overload and can get rate-limited for longer. The cost is parsing two header formats, seconds and HTTP date.

SHED_LOAD_WITH_BOUNDED_QUEUES — Shed load with bounded queues and an early 503 with `Retry-After` when they fill.
Rejecting at the door keeps accepted requests fast. If you leave a queue unbounded, overload becomes minutes of latency for every request, and clients time out on work the server still finishes. The cost is choosing a queue limit from measured capacity.

DRAIN_BEFORE_SHUTDOWN — Drain on `SIGTERM`: fail the readiness check, keep serving for a few seconds, then close the server and exit.
Kubernetes sends `SIGTERM` while load balancers still route to the pod, so use a `preStop` sleep or a handler delay. Node as PID 1 in a container has no default `SIGTERM` handler, so add one or use `--init`. If you exit at once, in-flight requests drop as 502s. The cost is slower rollouts.

OPEN_CIRCUIT_ON_FAILURE_RATE — Open a circuit breaker on the failure rate over a sliding window, with a half-open state that lets a few test calls through.
Resilience4j defaults to a 50% failure rate over a 100-call window; while open, return a fallback or the error from `RETURN_DO_NOT_RETRY_ERRORS`. If you count consecutive failures, the breaker flaps under partial outages. If you omit half-open, it never recovers on its own. The cost is tuning thresholds per dependency.

# Output Shape

WRAP_CALL_LIKE_EXAMPLE — Wrap an outbound call with a timeout, a bounded retry on transient errors only, and an idempotency key, as below.
The key is made once per operation, so every attempt carries the same one. The cost is passing the key through.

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

SET_TIMEOUTS_FROM_LATENCY_CHECK — Confirm every outbound call sets an explicit timeout.
RETRY_ONLY_SAFE_OPERATIONS_CHECK — Confirm no non-idempotent write is retried without an idempotency key.
CONFIGURE_RETRIES_EXPLICITLY_CHECK — Confirm no retry decorator is used without an exception filter and a stop condition.
DEAD_LETTER_INVALID_PAYLOADS_CHECK — Confirm a test enqueues an old-shape payload and finds one dead-letter row, no side effect, and no retry scheduled.
RETRY_AT_ONE_LAYER_CHECK — Confirm a retried call is not also retried by its caller or by a client library underneath.
WRAP_CALLS_IN_TOTAL_DEADLINE_CHECK — Run a call against a server that sends one byte per second and confirm it fails at the deadline.
RERAISE_CANCELLATION_CHECK — Confirm no `except BaseException`, bare `except`, or `except CancelledError` block ends without re-raising.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
