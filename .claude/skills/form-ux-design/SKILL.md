---
name: form-ux-design
description: Use when building or changing a form in a web or mobile app - sign-up, login, checkout, settings, or any data entry - including labels, input types, autocomplete, validation timing, and error messages. Not for the wording alone; use ux-writing.
---

# Intent

Produce forms that users complete on the first try: labelled fields with the right input types and autocomplete, validation that waits for the user, and errors that say how to fix the problem.
When entries conflict or none applies, choose the version that asks the user for less typing and less memory.

# Reasoning Principles

ADD_AUTOCOMPLETE_TOKENS — Add the matching `autocomplete` token and input type to every field that collects personal data.
Tokens such as `email`, `tel`, `postal-code`, `cc-number`, and `one-time-code` let browsers and password managers fill the field. Valid tokens satisfy WCAG 2.2 criterion 1.3.5 Identify Input Purpose, and `type="email"` and `inputmode="numeric"` bring up the right mobile keyboard. If you make up a token, the field fails that criterion. Following this costs nothing.

VALIDATE_AFTER_FIELD_IS_LEFT — Validate a field after the user leaves it or on submit, never while they are still typing.
Baymard recommends checking on leaving the field, and GOV.UK validates only on submit. Use blur validation for short forms and submit validation for long multi-page ones. If you show errors while the user types, they are premature, and Baymard's checkout testing found them confusing. The cost is a later error for some mistakes.

CLEAR_ERRORS_ON_FIX — Clear a field's error as soon as its input becomes valid, checking on each keystroke after an error is shown.
Live re-checking only after an error avoids premature messages. If you leave an error visible after the fix, users doubt their input, as Baymard notes. The cost is a little more validation logic.

SHOW_ERROR_SUMMARY_AT_TOP — Show a summary of all errors at the top of the form, linked to each field, with the same message next to each field.
GOV.UK uses this pattern, and you move focus to the summary on a failed submit. If you show only field messages, users who miss one may not learn what to fix. The cost is a summary component.

WRITE_ERRORS_AS_INSTRUCTIONS — Write each error as an instruction in the label's words, such as "Enter address line 1", without "invalid", "please", or "oops".
A message that says what to do gets fixed faster. If you write a generic message like "This field is required", or a word like "invalid", it adds nothing, and GOV.UK rules both out. Following this costs nothing.

KEEP_ENTERED_VALUES — Keep every value the user entered when showing errors, including the fields that passed.
GOV.UK says never to clear fields on error, so users can see and edit what went wrong. If your form resets after an error, users often abandon it. Following this costs nothing.

PREFILL_KNOWN_INFORMATION — Prefill or offer to reuse information the user already gave earlier in the same process.
WCAG 2.2 criterion 3.3.7 Redundant Entry, level A, requires it. If you ask for a shipping address twice, you make the common failure; offer "same as billing". The cost is carrying state between steps.

SIZE_TARGETS_AT_LEAST_24PX — Size tap and click targets at least 24 by 24 CSS pixels, or space them so their centres are 24 pixels apart.
WCAG 2.2 criterion 2.5.8 sets this minimum at level AA, and platform guidelines ask for more, such as 44 points on iOS. If you leave checkboxes and close icons small, you get the usual failures. The cost is layout space.

USE_TEXT_INPUTS_FOR_NUMBERS — Use `type="text"` with `inputmode="numeric"` for codes, card numbers, and quantities, instead of `type="number"`.
GOV.UK also advises against number fields. If you use one, typing "12e" can give `value` "" with `badInput`, so the form reports a filled field as empty. In a Chromium 156 and WebKit probe, `valueAsNumber` rounded a 20-digit value to 12345678901234567000, and in Chromium a mouse wheel changed 5 to 6. The cost is parsing the text yourself.

STYLE_ERRORS_WITH_USER_INVALID — Style invalid fields with `:user-invalid`, never `:invalid`.
In the probe, an empty `required` field did not match `:user-invalid` on page load. If you style `:invalid`, that field matches before the user touches it, so a fresh form shows red borders. Following this costs nothing in current browsers.

DECLARE_NON_SUBMIT_BUTTON_TYPES — Declare `type="button"` on every button inside a form that does not submit it, such as "Show password" or "Add another".
A `<button>` without a type is a submit button. If you leave the type out, clicking a "Show" toggle submits the login form, as it did in the probe. The user sees validation errors or a half-filled request sent. Following this costs one attribute.

KEEP_SUBMIT_BUTTON_ENABLED — Keep the submit button enabled and explain the missing fields on submit, instead of disabling it until the form is valid.
An enabled button lets the user submit and learn which fields are missing. If you make it `disabled`, it leaves the tab order: in the probe, Shift+Tab skipped it entirely. Users cannot learn why it does not work, and screen readers may never announce it. The cost is the error summary from `SHOW_ERROR_SUMMARY_AT_TOP`.

REMOVE_MAXLENGTH_FROM_PASTES — Remove `maxlength` from fields people paste into, and report an over-long value as an error instead.
An error message tells the user that the value is too long. If you keep `maxlength="5"`, pasting "abcdefghij" keeps "abcde" with no message, as in the probe. A truncated reference number or IBAN fails later, and the user cannot see why. The cost is one length check in validation.

MARK_PASSWORD_PURPOSE — Mark sign-up and change-password fields `autocomplete="new-password"`, and login fields `current-password` with a `username` field.
Password managers offer a generated password only on `new-password`, and fill saved ones on `current-password`; major browsers ignore `autocomplete="off"` for logins. If a multi-step login has no hidden or read-only `username` field on the password step, the manager cannot match the account. Following this costs nothing.

SET_INPUT_FONT_TO_16PX — Set input text to at least 16 CSS pixels on mobile web.
iOS Safari zooms the page when a focused input's font is smaller, and the user must zoom out after every field. If you disable zoom with `maximum-scale` instead, you break pinch zoom, which WCAG 1.4.4 needs. The cost is larger form text.

SET_ENTER_KEY_HINT — Set `enterkeyhint` on mobile fields, such as `next` within a form and `send` or `search` on the last field.
The keyboard's action key then names what Enter does. Browsers submit a form on Enter only in some cases. In the probe a lone field submitted, while two fields with no submit button did nothing. Test Enter on each form. Following this costs one attribute.

ASK_ONE_THING_PER_PAGE — Ask one question or a few related fields per page in long forms, such as applications and checkouts.
GOV.UK's research-based pattern shows that one thing per page reduces errors and lets each page validate, save, and branch on its own. It also keeps mobile pages short. The cost is more pages and a "check your answers" page.

ACCEPT_NAMES_AS_WRITTEN — Accept names as one free-text field of any length and character, and ask for a separate field only when a system needs it.
Many people have one name, several family names, or names with apostrophes and accents, as W3C's internationalisation guide on personal names documents. If you split names into first and last and validate letters, you reject real users. The cost is a free-text field downstream.

# Output Shape

MARK_UP_FIELD_LIKE_EXAMPLE — Mark up each field with its label, type, autocomplete token, and a linked error, as below.
`aria-describedby` ties the hint and error to the input for screen readers. The cost is a few attributes per field.

```html
<label for="postcode">Postcode</label>
<p id="postcode-hint">For example, SW1A 1AA</p>
<input id="postcode" name="postcode" type="text" autocomplete="postal-code"
       aria-describedby="postcode-hint postcode-error" aria-invalid="true" value="SW1A">
<p id="postcode-error">Enter a full postcode, like SW1A 1AA</p>
```

# Validation

GIVE_EVERY_FIELD_VISIBLE_LABEL_CHECK — Confirm every input has a visible `<label>` or platform equivalent.
ADD_AUTOCOMPLETE_TOKENS_CHECK — Confirm every personal-data field has a valid `autocomplete` token and a matching type or input mode.
VALIDATE_AFTER_FIELD_IS_LEFT_CHECK — Confirm no field shows an error before the user leaves it or submits.
KEEP_ENTERED_VALUES_CHECK — Confirm a failed submit keeps every entered value.
WRITE_ERRORS_AS_INSTRUCTIONS_CHECK — Confirm no error message says only "invalid" or "required".
USE_TEXT_INPUTS_FOR_NUMBERS_CHECK — Confirm no field for codes, card numbers, phone numbers, or ids uses `type="number"`.
DECLARE_NON_SUBMIT_BUTTON_TYPES_CHECK — Confirm every `<button>` inside a form that does not submit it has `type="button"`.
MARK_PASSWORD_PURPOSE_CHECK — Confirm every password field has `new-password` or `current-password` as its `autocomplete` token.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
