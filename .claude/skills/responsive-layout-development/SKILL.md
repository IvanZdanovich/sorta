---
name: responsive-layout-development
description: Use when writing or fixing CSS or Tailwind layout for a web app - pages or components that must work from phone to desktop, sidebars and grids, full-height sections, fluid typography, overflow bugs, or a page that feels wrong when tapped on a phone. Not for shared components; use react-design-system-development.
---

# Intent

Produce layouts that reflow at 320 CSS pixels without horizontal scrolling, adapt components to their container, and keep text resizable by the user.
When entries conflict or none applies, choose the layout that lets content set its own size over one with fixed widths.

# References

| Situation                                                           | File                                                          |
| ------------------------------------------------------------------- | ------------------------------------------------------------- |
| Taps, the on-screen keyboard, or browser bars feel wrong on a phone | `references/phone-tap-highlight-keyboard-and-browser-bars.md` |

# Reasoning Principles

PAGE_REFLOWS_AT_320PX_WITHOUT_SIDEWAYS_SCROLL — WCAG 2.2 criterion 1.4.10 (AA) requires it; it equals a 1280-pixel screen at 400% zoom.
Wrong: keep fixed-width containers, long unbroken strings, or wide tables. The page usually scrolls sideways.
Check: Run the changed pages at 320 CSS pixels wide and confirm no horizontal scrollbar on the page.
Cost: use `min-width: 0` on flex children and `overflow-wrap: anywhere` for long strings.

ONLY_MAP_DIAGRAM_TABLE_SCROLLS_IN_OWN_CONTAINER — Wrap a wide table in an element with `overflow-x: auto`; the headings, search, and pagination around it still reflow.
Wrong: skip the wrapper. The page itself scrolls sideways.
Check: the page itself does not scroll sideways.

CONTAINER_QUERY_FOR_COMPONENT_IN_DIFFERENT_WIDTHS — Set `container-type: inline-size` on the parent, and query `@container (width > 30rem)`.
Wrong: use a media query. It cannot tell the two places apart, because the viewport width is the same.
Check: a card adapts in a sidebar and in a main column at the same viewport.

FULL_HEIGHT_100SVH_OR_100DVH_NOT_100VH — `100svh` is the default; `100dvh` follows the toolbar but resizes content while scrolling and can hurt performance.
Wrong: use `100vh`. The expanded mobile browser toolbar hides content.
Check: no full-height section uses `100vh`.

FONT_SIZE_IN_REM_AND_CLAMP_HAS_REM_TERM — Write `clamp(1rem, 0.9rem + 0.5vw, 1.25rem)`, which follows both the browser setting and the viewport.
Wrong: size in `px`. The setting is ignored. If you size from `vw` alone, text does not grow with page zoom and can fail WCAG 1.4.4's 200% resize.
Check: font sizes use `rem` and every `clamp()` font size includes a `rem` term.

FLEX_ITEM_MIN_WIDTH_0_FOR_TEXT_CODE_TABLES — Flex items default to `min-width: auto`, so they never shrink below their longest word.
Wrong: keep the default. The page can scroll sideways. In a Chromium 156 and WebKit probe, a long URL made an item in a 300-pixel row 987 pixels wide. With `min-width: 0` and `overflow-wrap: anywhere` it stayed at 288.
Check: Run the page at 320 pixels with a long unbroken string in each text slot and confirm `scrollWidth` equals the viewport width.

GRID_COLUMN_MINMAX_0_1FR_NOT_PLAIN_1FR — `1fr` means `minmax(auto, 1fr)`, so a column grows to fit its widest child.
Wrong: use plain `1fr`. Wide content stretches it: a `pre` block made one column 1,092 pixels wide in a 300-pixel grid. In the probe, `minmax(0, 1fr)` kept it at 150, and the block scrolled inside.
Check: a `pre` block in a column scrolls inside it.

QUERY_CONTAINER_GETS_WIDTH_FROM_OUTSIDE — Set `width: 100%` or a grid track; `container-type: inline-size` takes no width from content.
Wrong: give no outside width. The container can collapse. The card then rendered in its narrowest layout or vanished.
Check: no query container inside a flex row is 0 pixels wide.

SIZES_ON_EVERY_W_DESCRIPTOR_SRCSET — Match `sizes` to the rendered width at each breakpoint; without it the browser assumes the full viewport.
Wrong: omit it. You download too much: at 400 pixels and 2x density, an image shown at 200 pixels fetched the 800w file. `sizes="200px"` fetched 400w, a quarter of the pixels, and desktop waste grows.
Check: every `img` and `source` with `w` descriptors in `srcset` also has `sizes`.

OVERFLOW_X_CLIP_NOT_HIDDEN_ON_PAGE_WRAPPER — `overflow-x: hidden` turns the wrapper into a scroll container, and `overflow-x: clip` does not.
Wrong: use `hidden`. `position: sticky` headers inside stop sticking: in the probe, one scrolled away at -1,500 pixels, but stayed at 0 under `clip`. `hidden` on `body` also hides the real overflow bug.
Check: a `position: sticky` header inside the wrapper still sticks.

FULL_BLEED_BY_WIDTH_100_PERCENT_NOT_100VW — Use `width: 100%` or negative margins; `100vw` includes a classic scrollbar, such as on Windows.
Wrong: use `100vw`. The section is wider than the page and causes a sideways scroll. A Mac with overlay scrollbars never shows it.
Check: no section uses `100vw`.

SAFE_AREA_INSET_PADDING_AND_VIEWPORT_FIT_COVER — Pad fixed bars with `env(safe-area-inset-*)`, and use `max()` to keep a minimum; without `viewport-fit=cover` the values are 0.
Wrong: miss either part. A bottom bar sits under the home indicator.
Check: both parts are present wherever a bar is fixed.

HOVER_EFFECTS_BEHIND_HOVER_HOVER_POINTER_FINE — Use `@media (hover: hover) and (pointer: fine)`, and keep every hover action reachable by tap.
Wrong: leave hover ungated. The first tap on touch screens often triggers it and leaves it stuck. Menus that open only on hover cannot be opened at all.
Check: each menu opens by tap on a touch screen.

OVERSCROLL_BEHAVIOR_CONTAIN_ON_MODAL_AND_DRAWER — It stops a scroll that reaches the end of the panel from moving the page behind it.
Wrong: keep the default. In a Chromium 160 probe, scrolling on past the end of a fixed panel moved the page 900 pixels, against 0 with `contain`.
Check: scrolling to the end of an open panel leaves the page behind it in place.

TOUCH_ACTION_LEAVES_DRAG_DIRECTION_TO_YOUR_CODE — Set `pan-y` on a sideways carousel and `none` on a drawing area, so the browser does not scroll instead.
Wrong: handle only pointer events and test with a mouse. On a phone the browser starts to scroll, sends `pointercancel`, and the drag stops.
Check: a drag on a real phone, or with touch input emulated, runs to its end without `pointercancel`.

VISUAL_TEST_VIEWPORT_AT_320_PIXELS — It equals 1280 pixels at 400% zoom, so zoomed desktop users hit the same layout.
Wrong: test at 375 pixels only. A page that fails WCAG 1.4.10 at 400% zoom still looks fine.
Check: the visual tests include a 320-pixel viewport.

# Output Shape

CARD_GRID_AUTO_FIT_MINMAX_WITH_CONTAINER_QUERY — The grid sets the column count, and each card adapts to its own width, as below.
Wrong: set the column count by viewport breakpoints. The grid breaks as soon as it sits beside a sidebar.
Check: the grid has no media query for its column count.

```css
.cards { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); }
.card { container-type: inline-size; }
@container (width > 28rem) {
  .card-body { display: grid; grid-template-columns: 8rem 1fr; }
}
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
