---
name: visual-regression-testing
description: Use when adding or fixing screenshot tests with Playwright `toHaveScreenshot`, Storybook, or Chromatic, when a visual test fails or flakes, or when updating screenshot baselines. Not for user-flow tests; use end-to-end-testing.
---

# Intent

Produce screenshot tests that fail only on real visual changes, with baselines made in a fixed environment and updated only after a reviewed diff.
When entries conflict or none applies, choose removing the source of variation over loosening the comparison.

# Reasoning Principles

GENERATE_BASELINES_IN_CONTAINER — Generate and compare baselines in the same container image, such as the official Playwright image, locally and in CI.
Playwright warns that rendering varies with operating system, version, settings, and hardware, and names baselines per browser and platform. If you make a baseline on a Mac, it fails on Linux CI for font smoothing alone. The cost is running screenshot tests in a container.

FREEZE_TIME_AND_DATA — Freeze the clock with `page.clock` and seed fixed data before taking a screenshot.
Fixed inputs make the screenshot depend only on the code. If you leave dates, relative times, and random or live data, they change between runs and fail every comparison. The cost is test setup.

MASK_VOLATILE_ELEMENTS — Mask or hide volatile elements, such as ads, maps, or video, with `mask` or `stylePath`, instead of raising the threshold.
A mask removes only the element that varies, drawn as a pink box, and Playwright already disables animations and hides the caret by default. If you raise the threshold or pixel allowance instead, you hide real regressions everywhere on the page. The cost is listing the volatile elements.

SET_TOLERANCE_IN_CONFIG — Set one small `maxDiffPixels` or `maxDiffPixelRatio` in the Playwright config, not per test.
A single value is reviewed once. The per-pixel `threshold` is a separate setting, which `LOWER_PIXEL_COLOR_THRESHOLD` covers. If you set tolerances per test, they drift upward with each flake, until tests pass on any change. The cost is tuning one number.

SCREENSHOT_REGIONS_NOT_PAGES — Screenshot the component or region the test is about, not the whole long page, where possible.
This is a practitioner default. If you screenshot the full page, any change anywhere fails it, so one header edit breaks dozens of tests and teaches people to update blindly. The cost is more, smaller tests.

VIEW_DIFF_BEFORE_UPDATING — View the diff images before running `--update-snapshots`, and update only for intended changes.
State in the change which baselines changed and why. If you update to make a failure pass, you accept the regression into the baseline. The cost is opening the report.

LOWER_PIXEL_COLOR_THRESHOLD — Lower the per-pixel colour `threshold` to about 0.05 in the config, because the default 0.2 hides real colour changes.
`maxDiffPixelRatio` counts only pixels that differ by more than `threshold`. If you keep the default, colour changes pass: in a Playwright 1.64 probe, #333333 to #666666 passed, and only #777777 failed. With 0.05, the change to #444444 failed, and an unchanged page passed three of three runs. The cost is noise from anti-aliasing on unstable fonts.

COMMIT_LINUX_BASELINES — Commit the baselines produced inside the Linux CI container, since Playwright names them per platform.
Generate with the same image as `GENERATE_BASELINES_IN_CONTAINER` and commit those files. If you commit Mac files, such as the probe's `color-darwin.png`, a Linux runner looks for `color-linux.png` and fails. The job discards the actual image it writes, so the test fails on every run. The cost is running updates through Docker.

PAUSE_SCRIPTED_ANIMATIONS — Pause JavaScript-driven animations before a screenshot, such as with an app flag or reduced-motion emulation the app respects.
Playwright's default `animations: "disabled"` stops CSS animations and transitions only; charts, carousels, and Lottie are scripted. If you leave them running, frames never match: in the probe, a `requestAnimationFrame` loop timed out the assertion, with 700 to 5,000 pixels changing. The cost is a test hook in the app.

FIX_LOCALE_AND_TIMEZONE — Fix `locale` and `timezoneId` in the Playwright config for screenshot projects.
In the probe the browser took its time zone from the host. If you leave it unset, one UTC timestamp renders as "1/16/2026" locally and would render as "1/15/2026" on a UTC runner. Number and date formats then differ between machines and fail as false changes. Following this costs two config lines.

WAIT_FOR_CONTENT_NOT_TIMEOUTS — Wait for the content a screenshot needs, such as `await expect(img).toHaveJSProperty("complete", true)` or `document.fonts.ready`, never a fixed sleep.
Lazy images, web fonts, and skeleton loaders arrive at different times on loaded CI machines. If you use a fixed `waitForTimeout`, it passes locally and captures a half-loaded page in CI. The cost is a wait per async element.

ADD_DARK_AND_RTL_PROJECTS — Add screenshot projects for dark mode and a right-to-left locale when the product supports them.
Use `colorScheme: "dark"` and a locale such as `ar` with `dir="rtl"`. If you do not test these themes, they break silently, since developers rarely open them. Mirrored icons and hard-coded light colours are the usual finds. The cost is more baselines to review.

# Output Shape

CONFIGURE_SNAPSHOTS_LIKE_THIS — Configure screenshot comparison once and write tests as below.
The config sets the tolerances, locale, and time zone, and the test fixes time and masks the live element. The cost is a few lines of setup.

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

GENERATE_BASELINES_IN_CONTAINER_CHECK — Confirm baselines are generated and compared in the same container image.
FREEZE_TIME_AND_DATA_CHECK — Confirm screenshot tests fix the clock and use seeded data.
VIEW_DIFF_BEFORE_UPDATING_CHECK — Confirm every changed baseline in the diff is named and explained in the change description.
LOWER_PIXEL_COLOR_THRESHOLD_CHECK — Confirm the screenshot config sets `threshold` at or below 0.1.
COMMIT_LINUX_BASELINES_CHECK — Confirm committed baselines carry the CI platform suffix, such as `-linux`.
