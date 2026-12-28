---
name: form-ux-design
description: Use when building or changing a form in a web or mobile app - sign-up, login, checkout, settings, or any data entry - including labels, input types, autocomplete, validation timing, and error messages. Not for the wording alone; use ux-writing.
---

# Intent

Produce forms that users complete on the first try: labelled fields with the right input types and autocomplete, validation that waits for the user, and errors that say how to fix the problem.
When entries conflict or none applies, choose the version that asks the user for less typing and less memory.

# Reasoning Principles

AUTOCOMPLETE_TOKEN_AND_INPUT_TYPE_ON_PERSONAL_FIELDS — Use tokens such as `email`, `tel`, `postal-code`, `cc-number`, and `one-time-code`.
Wrong: make up a token. The field fails that criterion.
Check: every personal-data field has a valid `autocomplete` token and a matching type or input mode.
Why: valid tokens satisfy WCAG 2.2 criterion 1.3.5 Identify Input Purpose, and `type="email"` and `inputmode="numeric"` bring up the right mobile keyboard.

FIELD_VALIDATED_ON_BLUR_OR_SUBMIT_NOT_WHILE_TYPING — Use blur for short forms, and submit for long multi-page ones, as GOV.UK does.
Wrong: show errors while the user types. They are premature, and Baymard's checkout testing found them confusing.
Check: no field shows an error before the user leaves it or submits.

ERROR_CLEARED_ON_FIRST_VALID_KEYSTROKE — Check each keystroke only after an error is shown.
Wrong: leave an error visible after the fix. Users doubt their input, as Baymard notes.
Check: the error goes away as soon as the input is right.

ERROR_SUMMARY_AT_TOP_LINKED_TO_FIELDS_AND_FOCUSED — Move focus to it on a failed submit, and repeat the same message next to each field.
Wrong: show only field messages. Users who miss one may not learn what to fix.
Check: a failed submit lands on the summary.

ERROR_IS_INSTRUCTION_IN_LABEL_WORDS — Write "Enter address line 1", without "invalid", "please", or "oops".
Wrong: write a generic message like "This field is required", or a word like "invalid". It adds nothing, and GOV.UK rules both out.
Check: no error message says only "invalid" or "required".

FAILED_SUBMIT_KEEPS_EVERY_VALUE — GOV.UK says never to clear fields on error.
Wrong: your form resets after an error. Users often abandon it.
Check: a failed submit keeps every entered value.

EARLIER_ANSWER_PREFILLED_OR_REUSED — WCAG 2.2 criterion 3.3.7 Redundant Entry (level A) requires it; offer "same as billing".
Wrong: ask for a shipping address twice. You make the common failure; offer "same as billing".
Check: no process asks the same fact twice.

TARGET_24_BY_24_CSS_PX_OR_24PX_CENTRE_SPACING — WCAG 2.2 criterion 2.5.8 (AA) sets this minimum; iOS asks for 44 points.
Wrong: leave checkboxes and close icons small. You get the usual failures.
Check: checkboxes and close icons were measured.

INPUTMODE_NUMERIC_TEXT_NOT_TYPE_NUMBER_FOR_CODES — Use `type="text"` with `inputmode="numeric"` for codes, card numbers, and quantities.
Wrong: use `type="number"`. Typing "12e" can give `value` "" with `badInput`, so the form reports a filled field as empty.
Check: no field for codes, card numbers, phone numbers, or ids uses `type="number"`.
Why: in a Chromium 156 and WebKit probe, `valueAsNumber` rounded a 20-digit value to 12345678901234567000, and in Chromium a mouse wheel changed 5 to 6. GOV.UK also advises against number fields.

INVALID_STYLE_BY_USER_INVALID_NOT_INVALID — `:user-invalid` does not match an empty `required` field on page load.
Wrong: style `:invalid`. That field matches before the user touches it, so a fresh form shows red borders.
Check: no stylesheet uses `:invalid`.

TYPE_BUTTON_ON_EVERY_NON_SUBMIT_BUTTON — Set `type="button"` on "Show password" or "Add another"; a `<button>` without a type submits.
Wrong: leave the type out. Clicking a "Show" toggle submits the login form, as it did in the probe. The user sees validation errors or a half-filled request sent.
Check: every `<button>` inside a form that does not submit it has `type="button"`.

SUBMIT_BUTTON_ENABLED_MISSING_FIELDS_SHOWN_ON_SUBMIT — An enabled button lets the user learn which fields are missing, through `ERROR_SUMMARY_AT_TOP_LINKED_TO_FIELDS_AND_FOCUSED`.
Wrong: make it `disabled`. It leaves the tab order: in the probe, Shift+Tab skipped it entirely. Users cannot learn why it does not work, and screen readers may never announce it.
Check: no submit button is `disabled` because of missing fields.

NO_MAXLENGTH_ON_PASTED_FIELDS_ERROR_INSTEAD — Report an over-long value as an error.
Wrong: keep `maxlength="5"`. Pasting "abcdefghij" keeps "abcde" with no message, as in the probe. A truncated reference number or IBAN fails later, and the user cannot see why.
Check: pasting a long value shows a message.

NEW_PASSWORD_OR_CURRENT_PASSWORD_WITH_USERNAME — Sign-up and change fields get `autocomplete="new-password"`; login fields get `current-password` and a `username` field.
Wrong: leave out a hidden or read-only `username` field on the password step of a multi-step login. The password manager cannot match the account.
Check: every password field has `new-password` or `current-password` as its `autocomplete` token.
Why: password managers offer a generated password only on `new-password`, and major browsers ignore `autocomplete="off"` for logins.

INPUT_FONT_16PX_OR_MORE_ON_MOBILE_WEB — iOS Safari zooms the page when a focused input's font is smaller.
Wrong: disable zoom with `maximum-scale` instead. You break pinch zoom, which WCAG 1.4.4 needs.
Check: no input is under 16 CSS pixels on a phone.

ENTERKEYHINT_NEXT_OR_SEND_AND_ENTER_TESTED — Set `enterkeyhint` to `next` within a form, and `send` or `search` on the last field.
Wrong: assume Enter submits. In a probe, a lone field submitted, but two fields with no submit button did nothing.
Check: Enter was tested on each form.

ONE_QUESTION_PER_PAGE_IN_LONG_FORMS — It fits applications and checkouts; each page validates, saves, and branches on its own.
Wrong: put the whole application on one page. One late error sends the user back through all of it.
Check: the flow ends with a "check your answers" page.

NAME_AS_ONE_FREE_TEXT_FIELD — Accept any length and character; ask for a separate field only when a system needs it.
Wrong: split names into first and last and validate letters. You reject real users.
Check: a single name, an apostrophe, and an accent all pass.
Why: Many people have one name, several family names, or names with apostrophes and accents, as W3C's internationalisation guide on personal names documents.

# Output Shape

FIELD_MARKUP_LABEL_HINT_ERROR_ARIA_DESCRIBEDBY — `aria-describedby` ties the hint and error to the input for screen readers, as below.
Wrong: place the error beside the field with no link. A screen reader never reads it with the field.
Check: each field follows the shape.

```html
<label for="postcode">Postcode</label>
<p id="postcode-hint">For example, SW1A 1AA</p>
<input id="postcode" name="postcode" type="text" autocomplete="postal-code"
       aria-describedby="postcode-hint postcode-error" aria-invalid="true" value="SW1A">
<p id="postcode-error">Enter a full postcode, like SW1A 1AA</p>
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
GIVE_EVERY_FIELD_VISIBLE_LABEL_CHECK — Confirm every input has a visible `<label>` or platform equivalent.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
