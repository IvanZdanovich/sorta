---
name: end-to-end-testing
description: Use when writing, fixing, or de-flaking end-to-end tests with Playwright for web apps or Maestro or Detox for mobile apps, including locators, waits, login setup, test data, and CI traces. Not for screenshot tests; use visual-regression-testing.
---

# Intent

Produce end-to-end tests that act like a user, wait on the page instead of the clock, run independently in parallel, and leave a trace when they fail in CI.
When entries conflict or none applies, choose the test that would still pass after a harmless markup change.

# Reasoning Principles

LINT_FLOATING_PROMISES — Lint end-to-end tests with `@typescript-eslint/no-floating-promises` and run `tsc --noEmit` in CI.
Playwright recommends this rule. If you miss an `await`, the action or assertion runs after the test has finished, so the test passes without checking anything. The cost is a typed lint setup.

USE_ACCOUNT_PER_WORKER — Use a separate test account per parallel worker when tests change server-side state.
Playwright's guide names the account with `testInfo.parallelIndex`. If two workers edit the same account's data, they break each other. The cost is several test accounts.

STUB_THIRD_PARTY_SERVICES — Stub external services such as payment, maps, and analytics with `page.route`.
Playwright advises testing only what you control. If you call live third parties, they add rate limits, outages, and costs to every run. The cost is keeping stub responses realistic.

SAVE_INDEXEDDB_IN_AUTH_STATE — Save auth state with `storageState({ indexedDB: true })` when the app keeps its session in IndexedDB, and log in per test when it uses `sessionStorage`.
In a Playwright 1.64 probe, the saved state held `localStorage` only: IndexedDB appeared only with the option, and `sessionStorage` never. Firebase Auth and several SDKs keep tokens in IndexedDB. If you reuse a state without those tokens, tests start logged out and fail with confusing redirects. The cost is a different login path for those apps.

FAIL_CI_ON_FLAKY_TESTS — Fail CI on tests that pass only on retry, with `failOnFlakyTests: true` or `--fail-on-flaky-tests`.
The option turns a flaky test into a failed run. If you only retry, with `retries: 1`, a test that fails then passes is reported as "1 flaky" and the run exits 0, not 1. Retries then hide real races until they break production. The cost is fixing flaky tests at once.

SET_SERVICE_WORKERS_TO_BLOCK — Set `serviceWorkers: "block"` when tests stub requests with `page.route` on an app that registers a service worker.
Playwright's docs say requests handled by a service worker bypass `page.route`. If you leave workers on, a PWA or a browser MSW setup serves cached or mocked data while the test thinks its stub ran. The cost is not testing the service worker in those tests.

RUN_AGAINST_PRODUCTION_BUILD — Run end-to-end tests against a production build served locally, not the dev server.
Use the `webServer` option with the build and start commands; this is practitioner consensus. If you test the dev server, it compiles each route on first request. The first test in a route then hits timeouts that production never has, and dev builds add extra checks and warnings. The cost is a build before each run.

CREATE_DATA_THROUGH_API — Create test data through the API or database with the `request` fixture, and use the UI only for the flow under test.
Playwright's `request` context shares cookies with the browser context. If you click through three screens to create an order before testing refunds, each test loses seconds and can fail for unrelated reasons. The cost is an API or seed helper for each entity.

SHARD_WITH_BLOB_REPORTS — Shard long suites across CI machines with `--shard=1/4` and the `blob` reporter, then join them with `merge-reports`.
Set `fullyParallel: true` so shards balance by test, not by file. If you skip blob reports, each shard writes its own HTML report and failures are spread across artifacts. The cost is a merge job.

INSTALL_CLOCK_BEFORE_NAVIGATION — Install the fake clock with `page.clock.install()` before `page.goto` when testing timers, idle logouts, or countdowns.
After the install, `page.clock.runFor("30:00")` moves a 30-minute session timeout in milliseconds. If you install late, timers created earlier run on real time and cannot be fast-forwarded. If you use only `setFixedTime`, `Date` freezes but timers stay real. The cost is one call in the right place.

# Output Shape

WRITE_TEST_LIKE_EXAMPLE — Write a test with user-facing locators and auto-waiting assertions, as below.
The test reads like the user's steps and waits on the page state. The cost is accessible names on the controls.

```ts
test("user archives a project", async ({ page }) => {
  await page.goto("/projects");
  await page.getByRole("row", { name: /Atlas/ }).getByRole("button", { name: "Archive" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Archive project" }).click();
  await expect(page.getByRole("status")).toHaveText("Atlas archived");
  await expect(page.getByRole("row", { name: /Atlas/ })).toHaveCount(0);
});
```

# Validation

LOG_IN_ONCE_IN_SETUP_CHECK — Confirm the auth state folder is git-ignored.
SAVE_INDEXEDDB_IN_AUTH_STATE_CHECK — Run a reused-auth test in a fresh context and confirm it starts logged in.
FAIL_CI_ON_FLAKY_TESTS_CHECK — Confirm the CI config sets `failOnFlakyTests` or passes `--fail-on-flaky-tests`.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
