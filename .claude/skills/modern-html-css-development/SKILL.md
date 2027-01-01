---
name: modern-html-css-development
description: Use when building a dropdown, tooltip, popover, modal dialog, toast, auto-growing field, or styled select with modern HTML and CSS, or deciding whether a new browser feature is safe to ship. Not for page layout; use responsive-layout-development.
---

# Intent

Produce overlays and fields that the browser itself places, closes, and focuses, with no script where an attribute does the job.
When entries conflict or none applies, keep what the project already uses, then choose the feature with the wider browser support.

# Reasoning Principles

FEATURE_STATUS_FROM_WEB_FEATURES_DATA_NOT_MEMORY — Read it at webstatus.dev or in the `web-features` npm package; support changes every month.
Wrong: reject CSS anchor positioning as "Chrome only". It has worked in Chrome, Firefox, and Safari since December 2026.
Check: you looked up each feature newer than three years in this session.
Why: Baseline is the shared label for features that work in all major browsers.

NEWLY_AVAILABLE_FEATURE_HAS_SUPPORTS_FALLBACK — Baseline calls a feature "widely available" only 30 months after the last major browser added it.
Wrong: ship `position-area` alone. A visitor on last year's phone sees the menu in the middle of the screen.
Check: with the feature turned off, the task can still be finished.

PROJECT_OVERLAY_LIBRARY_KEPT_FOR_ITS_WIDGETS — Use native elements in a project with no library, or for a part the library lacks.
Wrong: replace two Radix menus with `popover` and leave the rest. The app then has two sets of focus and closing rules.
Check: one kind of widget has one implementation in the project.

POPOVER_ATTRIBUTE_FOR_OVERLAY_NOT_Z_INDEX — An open popover is in the top layer, which the browser paints above everything else.
Wrong: use `position: absolute` and a large `z-index`. A parent with `overflow: hidden` still cuts the menu off.
Check: no new overlay sets `z-index`.

POPOVER_ADDS_NO_ROLE_AND_NO_ARROW_KEYS — It handles showing, closing, and Tab order only.
Wrong: put `role="menu"` on a popover and stop there. In a Chromium 160 probe, the arrow keys did nothing.
Check: a list of plain links or buttons has no menu role, and a real menu or combobox comes from a library.

ANCHORED_POPOVER_FLIPS_BLOCK_INLINE_AND_BOTH — Write `position-try-fallbacks: flip-block, flip-inline, flip-block flip-inline`, for each edge and corner.
Wrong: set only `flip-block`. With the button in the bottom right corner, the menu covered it in Chromium 161, Firefox 162, and WebKit 27.2.
Check: with the button in each corner of the window, the open menu does not cover it.

TOOLTIP_POPOVER_HINT_NOT_AUTO — An `auto` popover closes the other `auto` popovers, and a `hint` does not.
Wrong: use `popover` for a tooltip inside an open menu. The menu closes when the tooltip appears.
Check: a tooltip can show while a menu is open.

DIALOG_OPENED_BY_SHOWMODAL_NOT_OPEN_ATTRIBUTE — Use `showModal()` or a button with `command="show-modal"`.
Wrong: write `<dialog open>` or set `open` from React state. Escape does nothing, and the page behind stays active.
Check: the open dialog matches the `:modal` selector.

COMMANDFOR_AND_POPOVERTARGET_BUTTON_HAS_TYPE_BUTTON — It matters inside a `<form>`, where a button without a type submits.
Wrong: leave the type out. In a Chromium 160 probe, `commandfor` did nothing, and `popovertarget` submitted the form.
Check: every button with one of these attributes has `type="button"`.

DIALOG_CLOSEDBY_ANY_ONLY_WITHOUT_TYPED_INPUT — `closedby="any"` closes on a click outside; the default for a modal dialog is Escape only.
Wrong: use it on an edit form. One stray tap beside the dialog loses the text.
Check: no dialog with `closedby="any"` holds a text field.

DIALOG_CANCEL_BUTTON_SKIPS_FORM_VALIDATION — Use `<button type="button" commandfor="edit" command="close">`, or add `formnovalidate`.
Wrong: put a plain Cancel button in `<form method="dialog">`. With an empty required field, it closed nothing in three browser engines.
Check: Cancel closes the dialog while a required field is empty.

PAGE_SCROLL_LOCKED_BY_HTML_HAS_DIALOG_MODAL — Write `html:has(dialog:modal) { overflow: hidden; }`, and add `scrollbar-gutter: stable` to stop a sideways jump.
Wrong: trust `showModal()` to stop scrolling. In a Chromium 160 probe, the page behind moved 900 pixels.
Check: the wheel does not move the page while a dialog is open.

TOAST_WITH_BUTTON_PLACED_INSIDE_OPEN_MODAL — A modal makes everything outside it inactive, even a popover shown later on top.
Wrong: keep one toast container on `body`. "Undo" is visible over the dialog, but clicks do not reach it.
Check: the toast's button works while a modal dialog is open.

DISPLAY_SET_ONLY_ON_OPEN_DIALOG_OR_POPOVER — Write `dialog[open]` and `:popover-open` in the selector.
Wrong: write `dialog { display: flex; }`. It beats the browser's `display: none`, so the closed dialog stays on the page.
Check: a closed dialog and a closed popover have a height of 0.

FIELD_SIZING_CONTENT_HAS_MIN_AND_MAX_SIZE — `field-sizing: content` grows a textarea with its text and replaces a resize script.
Wrong: set it alone. In a Chromium 160 probe, 60 lines made a field 921 pixels high, and an empty input was 9 pixels wide.
Check: the field has a `max-height`, and a single-line input has a `min-width`.

STYLED_SELECT_IS_REAL_SELECT_WITH_BASE_SELECT — `appearance: base-select` allows full styling; browsers without it, such as Firefox, show the normal control.
Wrong: rebuild a select from `div` elements for its look. Phones lose their own picker, and forms lose the value.
Check: the value is submitted with styles turned off.

# Output Shape

MENU_MARKUP_POPOVERTARGET_WITH_POSITION_AREA — The button is the anchor by default, so no `anchor-name` is needed, as below.
Wrong: add listeners for click, Escape, and outside clicks. The browser already handles all three.
Check: the menu opens and closes with JavaScript turned off.

```html
<button type="button" popovertarget="invoice-actions">Actions</button>
<div id="invoice-actions" popover>
  <a href="/invoices/7/edit">Edit</a>
  <a href="/invoices/7/copy">Copy</a>
</div>
<style>
  @supports (position-area: bottom) {
    #invoice-actions { margin: 0; position-area: bottom span-right; position-try-fallbacks: flip-block, flip-inline, flip-block flip-inline; }
  }
</style>
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
KEYBOARD_ONLY_CHECK — Confirm that Tab, Enter, and Escape open, use, and close each overlay, and that focus returns to its button.
SECOND_ENGINE_CHECK — Run the changed page in Firefox or Safari as well as in Chrome, and confirm the task can be finished.
