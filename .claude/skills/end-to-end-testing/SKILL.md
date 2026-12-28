---
name: end-to-end-testing
description: Use when writing, fixing, or de-flaking end-to-end tests with Playwright for web apps or Maestro or Detox for mobile apps, including locators, waits, login setup, test data, and CI traces. Not for screenshot tests; use visual-regression-testing.
---

# Intent

Produce end-to-end tests that act like a user, wait on the page instead of the clock, run independently in parallel, and leave a trace when they fail in CI.
When entries conflict or none applies, choose the test that would still pass after a harmless markup change.

# Reasoning Principles

NO_FLOATING_PROMISES_LINT_AND_TSC_NOEMIT_ON_E2E_TESTS — Playwright recommends `@typescript-eslint/no-floating-promises`; it needs a typed lint setup.
Wrong: miss an `await`. The action or assertion runs after the test has finished, so the test passes without checking anything.
Check: CI runs the lint rule and `tsc --noEmit` on the test folder.

TEST_ACCOUNT_PER_PARALLEL_WORKER_BY_PARALLELINDEX — This applies when tests change server-side state; name the account with `testInfo.parallelIndex`.
Wrong: two workers edit the same account's data. They break each other.
Check: no two workers log in with the same account.

THIRD_PARTY_PAYMENT_MAPS_ANALYTICS_STUBBED_BY_PAGE_ROUTE — Playwright advises testing only what you control; use `page.route` with realistic responses.
Wrong: call live third parties. They add rate limits, outages, and costs to every run.
Check: a run makes no request to a live third party.

STORAGESTATE_INDEXEDDB_TRUE_FOR_INDEXEDDB_SESSIONS — Use `storageState({ indexedDB: true })`; log in per test when the app uses `sessionStorage`.
Wrong: reuse a state without those tokens. Tests start logged out and fail with confusing redirects.
Check: Run a reused-auth test in a fresh context and confirm it starts logged in.
Why: In a Playwright 1.64 probe, the saved state held `localStorage` only: IndexedDB appeared only with the option, and `sessionStorage` never.

CI_FAILONFLAKYTESTS_TRUE_NOT_RETRIES_ONLY — Set `failOnFlakyTests: true` or pass `--fail-on-flaky-tests`, so a test that passes only on retry fails the run.
Wrong: only retry. With `retries: 1`, a test that fails then passes is reported as "1 flaky" and the run exits 0, not 1. Retries then hide real races until they break production.
Check: the CI config sets `failOnFlakyTests` or passes `--fail-on-flaky-tests`.

SERVICEWORKERS_BLOCK_WHEN_STUBBING_WITH_PAGE_ROUTE — Set `serviceWorkers: "block"`, because requests handled by a service worker bypass `page.route`.
Wrong: leave workers on. A PWA or a browser MSW setup serves cached or mocked data while the test thinks its stub ran.
Check: tests that stub requests on an app with a service worker set it.

E2E_AGAINST_LOCAL_PRODUCTION_BUILD_NOT_DEV_SERVER — Use the `webServer` option with the build and start commands; this is practitioner consensus.
Wrong: test the dev server. It compiles each route on first request. The first test in a route then hits timeouts that production never has, and dev builds add extra checks and warnings.
Check: `webServer` runs a build and starts it.

TEST_DATA_BY_API_OR_DB_UI_ONLY_FOR_FLOW_UNDER_TEST — The `request` fixture shares cookies with the browser context; each entity needs a seed helper.
Wrong: click through three screens to create an order before testing refunds. Each test loses seconds and can fail for unrelated reasons.
Check: the UI steps of each test belong to the flow it names.

SHARDS_WITH_BLOB_REPORTER_AND_MERGE_REPORTS — Use `--shard=1/4`, the `blob` reporter, and `merge-reports`; set `fullyParallel: true` to balance by test.
Wrong: skip blob reports. Each shard writes its own HTML report and failures are spread across artifacts.
Check: one merged report holds the failures of every shard.

PAGE_CLOCK_INSTALL_BEFORE_PAGE_GOTO — Call `page.clock.install()` first when you test timers, idle logouts, or countdowns.
Wrong: install late. Timers created earlier run on real time and cannot be fast-forwarded. If you use only `setFixedTime`, `Date` freezes but timers stay real.
Check: the install comes before every `page.goto` in timer tests.
Why: After the install, `page.clock.runFor("30:00")` moves a 30-minute session timeout in milliseconds.

# Output Shape

USER_FACING_LOCATORS_AND_AUTO_WAITING_ASSERTIONS — The test then reads like the user's steps and waits on the page state, as below.
Wrong: select by CSS class and sleep before asserting. The test breaks on a restyle and fails on a slow run.
Check: each locator uses a role, label, or text, and each assertion waits by itself.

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

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
LOG_IN_ONCE_IN_SETUP_CHECK — Confirm the auth state folder is git-ignored.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
