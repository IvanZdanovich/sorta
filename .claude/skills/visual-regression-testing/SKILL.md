---
name: visual-regression-testing
description: Use when adding or fixing screenshot tests with Playwright `toHaveScreenshot`, Storybook, or Chromatic, when a visual test fails or flakes, or when updating screenshot baselines. Not for user-flow tests; use end-to-end-testing.
---

# Intent

Produce screenshot tests that fail only on real visual changes, with baselines made in a fixed environment and updated only after a reviewed diff.
When entries conflict or none applies, choose removing the source of variation over loosening the comparison.

# Reasoning Principles

BASELINES_MADE_AND_COMPARED_IN_SAME_CONTAINER_IMAGE — Use the official Playwright image locally and in CI; rendering varies with system, version, and hardware.
Wrong: make a baseline on a Mac. It fails on Linux CI for font smoothing alone.
Check: baselines are generated and compared in the same container image.

PAGE_CLOCK_FROZEN_AND_FIXED_DATA_SEEDED — Use `page.clock`, so the screenshot depends only on the code.
Wrong: leave dates, relative times, and random or live data. They change between runs and fail every comparison.
Check: screenshot tests fix the clock and use seeded data.

VOLATILE_ELEMENT_MASKED_THRESHOLD_NOT_RAISED — Use `mask` or `stylePath` for ads, maps, or video; it hides only that element.
Wrong: raise the threshold or pixel allowance instead. You hide real regressions everywhere on the page.
Check: each element that varies has a mask, and no tolerance was raised for it.

ONE_MAXDIFFPIXELS_IN_CONFIG_NOT_PER_TEST — Set one small `maxDiffPixels` or `maxDiffPixelRatio`; the colour `threshold` is a separate setting.
Wrong: set tolerances per test. They drift upward with each flake, until tests pass on any change.
Check: no test sets its own tolerance.
Why: The per-pixel `threshold` is a separate setting, which `PIXEL_COLOR_THRESHOLD_0_05_NOT_DEFAULT_0_2` covers.

SCREENSHOT_COMPONENT_OR_REGION_NOT_FULL_PAGE — This is a practitioner default, at the cost of more, smaller tests.
Wrong: screenshot the full page. Any change anywhere fails it, so one header edit breaks dozens of tests and teaches people to update blindly.
Check: each full-page screenshot has a stated reason.

DIFF_IMAGES_VIEWED_BEFORE_UPDATE_SNAPSHOTS — Run `--update-snapshots` only for intended changes, and say which baselines changed and why.
Wrong: update to make a failure pass. You accept the regression into the baseline.
Check: every changed baseline in the diff is named and explained in the change description.

PIXEL_COLOR_THRESHOLD_0_05_NOT_DEFAULT_0_2 — `maxDiffPixelRatio` counts only pixels that differ by more than `threshold`, whose default is 0.2.
Wrong: keep the default. Colour changes pass: in a Playwright 1.64 probe, #333333 to #666666 passed, and only #777777 failed. With 0.05, the change to #444444 failed, and an unchanged page passed three of three runs.
Check: the screenshot config sets `threshold` at or below 0.1.

LINUX_CONTAINER_BASELINES_COMMITTED_NOT_DARWIN — Playwright names baselines per platform, so commit the files the CI image makes.
Wrong: commit Mac files, such as the probe's `color-darwin.png`. A Linux runner looks for `color-linux.png` and fails. The job discards the actual image it writes, so the test fails on every run.
Check: committed baselines carry the CI platform suffix, such as `-linux`.
Why: Generate with the same image as `BASELINES_MADE_AND_COMPARED_IN_SAME_CONTAINER_IMAGE` and commit those files.

SCRIPTED_ANIMATION_PAUSED_BY_APP_FLAG_OR_REDUCED_MOTION — Playwright's `animations: "disabled"` stops only CSS; charts, carousels, and Lottie are scripted.
Wrong: leave them running. Frames never match: in the probe, a `requestAnimationFrame` loop timed out the assertion, with 700 to 5,000 pixels changing.
Check: no scripted animation runs while a screenshot is taken.

LOCALE_AND_TIMEZONEID_FIXED_IN_CONFIG — Set `locale` and `timezoneId`; the browser otherwise takes its time zone from the host.
Wrong: leave it unset. One UTC timestamp renders as "1/16/2026" locally and would render as "1/15/2026" on a UTC runner. Number and date formats then differ between machines and fail as false changes.
Check: both are set for every screenshot project.

WAIT_FOR_IMAGE_COMPLETE_AND_FONTS_READY_NOT_TIMEOUT — Use `await expect(img).toHaveJSProperty("complete", true)` or `document.fonts.ready`; lazy content arrives late on busy CI machines.
Wrong: use a fixed `waitForTimeout`. It passes locally and captures a half-loaded page in CI.
Check: no screenshot test calls `waitForTimeout`.

DARK_AND_RTL_SCREENSHOT_PROJECTS_IF_SUPPORTED — Use `colorScheme: "dark"`, and a locale such as `ar` with `dir="rtl"`.
Wrong: do not test these themes. They break silently, since developers rarely open them. Mirrored icons and hard-coded light colours are the usual finds.
Check: each supported theme and direction has a project.

# Output Shape

SCREENSHOT_CONFIG_AND_TEST_SHAPE — The config sets tolerances, locale, and time zone; the test fixes time and masks the live element.
Wrong: repeat the settings in each test. They drift apart, and nobody reviews them.
Check: the config and tests follow the shape below.

```ts
// playwright.config.ts
export default defineConfig({
  use: { locale: "en-US", timezoneId: "UTC" },
  expect: { toHaveScreenshot: { maxDiffPixelRatio: 0.001, threshold: 0.05 } },
});

// invoice.spec.ts
test("invoice summary", async ({ page }) => {
  await page.clock.setFixedTime(new Date("2026-01-15T10:00:00Z"));
  await page.goto("/invoices/fixture-42");
  await expect(page.getByTestId("invoice-summary")).toHaveScreenshot({
    mask: [page.getByTestId("live-exchange-rate")],
  });
});
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
