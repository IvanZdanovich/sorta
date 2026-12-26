---
name: responsive-layout-development
description: Use when writing or fixing CSS or Tailwind layout for a web app - pages or components that must work from phone to desktop, sidebars and grids, full-height sections, fluid typography, or overflow bugs. Not for shared components; use react-design-system-development.
---

# Intent

Produce layouts that reflow at 320 CSS pixels without horizontal scrolling, adapt components to their container, and keep text resizable by the user.
When entries conflict or none applies, choose the layout that lets content set its own size over one with fixed widths.

# Reasoning Principles

MAKE_PAGES_REFLOW_AT_320PX — Make every page usable at 320 CSS pixels wide without horizontal scrolling.
WCAG 2.2 criterion 1.4.10 requires it at level AA, which equals a 1280-pixel screen at 400% zoom. Use `min-width: 0` on flex children and `overflow-wrap: anywhere` for long strings. If you keep fixed-width containers, long unbroken strings, or wide tables, the page usually scrolls sideways. The cost is testing at that width.

LET_ONLY_2D_CONTENT_SCROLL — Let only maps, diagrams, and data tables scroll in two dimensions, inside their own scroll container.
WCAG excepts content that needs two-dimensional layout, but the headings, search, and pagination around a table must still reflow. Wrap a wide table in an element with `overflow-x: auto`. If you skip the wrapper, the page itself scrolls sideways. The cost is a wrapper element.

USE_CONTAINER_QUERIES — Use container queries for components that appear in containers of different widths, such as a card in a sidebar and in a main column.
`container-type: inline-size` on the parent and `@container (width > 30rem)` let the card adapt to its own space, in all major browsers. If you use a media query, it cannot tell the two places apart, because the viewport width is the same. The cost is a containment declaration per container.

USE_SMALL_VIEWPORT_HEIGHT — Use `100svh`, or `100dvh` where the height must follow the toolbar, instead of `100vh` for full-height mobile sections.
MDN notes that `vh` currently equals the large viewport. If you use `100vh`, the expanded mobile browser toolbar hides content. `dvh` follows the toolbar but resizes content while scrolling and can hurt performance. The cost is choosing per section.

SIZE_TEXT_IN_REM — Size text in `rem`, and include a `rem` term in any fluid `clamp()` size.
`rem` follows the user's browser font setting, and `clamp(1rem, 0.9rem + 0.5vw, 1.25rem)` grows both ways. If you size in `px`, the setting is ignored. If you size from `vw` alone, text does not grow with page zoom and can fail WCAG 1.4.4's 200% resize. Following this costs nothing.

SET_FLEX_ITEM_MIN_WIDTH — Set `min-width: 0` on flex items that hold text, code, or tables of unknown width.
Flex items default to `min-width: auto`, so they never shrink below their longest word. If you keep the default, the page can scroll sideways. In a Chromium 156 and WebKit probe, a long URL made an item in a 300-pixel row 987 pixels wide. With `min-width: 0` and `overflow-wrap: anywhere` it stayed at 288. The cost is one declaration.

WRITE_GRID_COLUMNS_AS_MINMAX — Write flexible grid columns as `minmax(0, 1fr)` when a column can hold wide content, instead of plain `1fr`.
`1fr` means `minmax(auto, 1fr)`, so a column grows to fit its widest child. If you use plain `1fr`, wide content stretches it: a `pre` block made one column 1,092 pixels wide in a 300-pixel grid. In the probe, `minmax(0, 1fr)` kept it at 150, and the block scrolled inside. The cost is longer column definitions.

SIZE_QUERY_CONTAINERS_EXPLICITLY — Size every query container from outside, such as with `width: 100%` or a grid track, because it no longer takes width from its content.
`container-type: inline-size` applies size containment. If you give no outside width, the container can collapse: inside a flex row it was 0 pixels wide in both engines. The card then rendered in its narrowest layout or vanished. The cost is an explicit width on each container.

DECLARE_IMAGE_SIZES — Declare `sizes` on every image with a `w`-descriptor `srcset`, matching the rendered width at each breakpoint.
Without `sizes` the browser assumes the image fills the viewport. If you omit it, you download too much: at 400 pixels and 2x density, an image shown at 200 pixels fetched the 800w file. `sizes="200px"` fetched 400w, a quarter of the pixels, and desktop waste grows. The cost is keeping `sizes` in step with CSS.

CLIP_OVERFLOW_WITH_OVERFLOW_CLIP — Clip sideways overflow with `overflow-x: clip` instead of `overflow-x: hidden` on page wrappers.
`hidden` turns the wrapper into a scroll container, and `clip` does not. If you use `hidden`, `position: sticky` headers inside stop sticking: in the probe, one scrolled away at -1,500 pixels, but stayed at 0 under `clip`. `hidden` on `body` also hides the real overflow bug. Following this costs nothing in current browsers.

USE_PERCENT_WIDTH_FOR_BLEED — Use `width: 100%` or negative margins for full-bleed sections instead of `100vw`.
`100vw` includes the vertical scrollbar on desktop systems with classic scrollbars, such as Windows. If you use it, the section is wider than the page and causes a sideways scroll. A Mac with overlay scrollbars never shows it. The cost is a different full-bleed technique.

PAD_WITH_SAFE_AREA_INSETS — Pad fixed headers and bottom bars with `env(safe-area-inset-*)`, and add `viewport-fit=cover` to the viewport meta tag.
On phones with a notch or a home indicator, the inset values are 0 unless `viewport-fit=cover` is set. Use `max()` to keep a minimum padding. If you miss either part, a bottom bar sits under the home indicator. The cost is one meta change and padding rules.

GATE_HOVER_EFFECTS_BY_POINTER — Gate hover-only effects behind `@media (hover: hover) and (pointer: fine)`, and keep every hover action reachable by tap.
The media query applies hover styles only on devices with a mouse. If you leave hover ungated, the first tap on touch screens often triggers it and leaves it stuck. Menus that open only on hover cannot be opened at all. The cost is a tap path for each hover action.

TEST_REFLOW_AT_320_PIXELS — Test every page at 320 CSS pixels wide, which equals 1280 pixels at 400% zoom.
WCAG 1.4.10 Reflow requires content to fit without sideways scrolling at that width, except for maps, tables, and similar. Zoomed desktop users hit the same layout as small phones. The cost is one more viewport in visual tests.

# Output Shape

LAY_OUT_GRID_LIKE_EXAMPLE — Lay out a responsive card grid with an intrinsic grid and a container query, as below.
The grid sets the column count, and each card adapts to its own width. The cost is two declarations.

```css
.cards { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); }
.card { container-type: inline-size; }
@container (width > 28rem) {
  .card-body { display: grid; grid-template-columns: 8rem 1fr; }
}
```

# Validation

MAKE_PAGES_REFLOW_AT_320PX_CHECK — Run the changed pages at 320 CSS pixels wide and confirm no horizontal scrollbar on the page.
USE_SMALL_VIEWPORT_HEIGHT_CHECK — Confirm no full-height section uses `100vh`.
SIZE_TEXT_IN_REM_CHECK — Confirm font sizes use `rem` and every `clamp()` font size includes a `rem` term.
SET_FLEX_ITEM_MIN_WIDTH_CHECK — Run the page at 320 pixels with a long unbroken string in each text slot and confirm `scrollWidth` equals the viewport width.
DECLARE_IMAGE_SIZES_CHECK — Confirm every `img` and `source` with `w` descriptors in `srcset` also has `sizes`.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
