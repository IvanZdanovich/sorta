---
name: ux-writing
description: Use when writing or reviewing interface text in a web or mobile app - button and link labels, error and empty-state messages, alerts and confirmation dialogs, toasts, or headings. Not for translation setup; use app-localization.
---

# Intent

Produce interface text that tells users what happened and what to do, in few plain words, with one term per concept and the platform's capitalization.
When entries conflict or none applies, choose the wording a stressed first-time user understands at a glance.

# Reasoning Principles

BUTTON_LABEL_IS_OUTCOME_VERB_NOT_SUBMIT_OR_OK — Write "Send invoice" or "Delete project", never "Submit", "OK", or "Click here".
Wrong: use a generic label. Users must read the surrounding text to learn what happens.
Check: every changed button and link label names what happens after the click.

ERROR_SAYS_PROBLEM_AND_NEXT_STEP — Use plain words, and hide codes unless they help diagnosis.
Wrong: write "Something went wrong". The user is stuck.
Check: every error message names the problem and a next step.

ERROR_WITHOUT_BLAME_JOKE_INVALID_OR_INCORRECT — "Enter a date in the future" works better than "Invalid date".
Wrong: use jokes or blaming words. Humour goes stale on a repeated error, as NN/g notes, and users feel at fault.
Check: no error text holds one of these words.

MODAL_ALERT_ONLY_FOR_A_DECISION_NOW — Use inline text or a toast otherwise, and offer undo for a common action.
Wrong: show needless alerts. Each one trains users to dismiss the next one unread.
Check: each alert asks the user for a decision.

ALERT_TITLE_IS_THE_EVENT_BUTTONS_ARE_ACTIONS — "Discard draft?" with "Discard" and "Keep editing" needs no body text; mark a destructive button.
Wrong: title it "Error" or "Error 329347 occurred". The user learns neither what happened nor what to do.
Check: no alert button says "Yes" or "No".

EMPTY_STATE_HAS_STATUS_PURPOSE_AND_NEXT_BUTTON — Show a progress indicator while loading, not the empty text.
Wrong: leave a blank container. Users cannot tell whether the app is loading, broken, or empty.
Check: every list or panel that can be empty shows status, purpose, and an action.

SYSTEM_MESSAGE_WITHOUT_WE — Write "Unable to load messages", not "We're having trouble".
Wrong: write "we". Readers cannot tell who it is, especially in errors, as Apple's guidelines note.
Check: no system message holds "we".

ONE_TERM_PER_CONCEPT_FROM_WORD_LIST — Record the terms in a short list, as Apple recommends.
Wrong: call the same thing "workspace", "team", and "organization" on different screens. Users think they are different things.
Check: each concept uses one term across the changed screens.

TITLE_CASE_IOS_ALERT_BUTTONS_SENTENCE_CASE_ELSEWHERE — Microsoft's style guide uses sentence style for UI labels, buttons, and headings.
Wrong: mix styles in one screen. It looks careless.
Check: each screen uses one style per element kind.

FIRST_TWO_WORDS_TELL_LINES_APART — Write "Invoice 1042 paid"; people scanning lists often read only the first two words.
Wrong: write "Your payment for invoice 1042 has been received". Lines starting with "Your" or "The" look identical to a scanning eye.
Check: no two lines of a list start the same.

NUMERALS_EVEN_BELOW_TEN — Write "3 files" and "2 minutes"; numerals stand out and need no translation of number words.
Wrong: write "three". It blends into words.
Check: no interface text spells out a number.

TOGGLE_LABEL_NAMES_ON_STATE_NEVER_NEGATIVE — Write "Email me about new comments"; use a checkbox when changes wait for a Save button.
Wrong: write a negative label. "on" means "off", and users must solve a double negative before acting.
Check: no toggle or checkbox label contains "don't", "not", or "disable" phrased as the on state.

LINK_WORDS_REPEAT_IN_TARGET_TITLE_AND_BUTTON — Matching words act as a trail through the flow.
Wrong: a "Close account" link opens "Membership settings" with a "Continue" button. Users doubt they arrived at the right place.
Check: the screen a link opens repeats its words.

TOAST_WITH_ACTION_STAYS_UNTIL_DISMISSED — WCAG 2.2.1 Timing Adjustable covers the time a user needs to reach a button such as Undo.
Wrong: a message with a button dismisses itself. Screen-reader and slow users have no time to reach it. A message that vanishes in 4 seconds also leaves no trace to reread.
Check: no toast with a button closes by a timer.

IOS_PURPOSE_STRING_NAMES_FEATURE_AND_BENEFIT — Write "Scan receipts to add expenses" in `NSCameraUsageDescription` and similar strings.
Wrong: write "This app needs camera access". Apple's App Review guideline 5.1.1 rejects such vague purposes. Users also deny prompts they cannot connect to a feature.
Check: every iOS usage-description string names a specific feature.

SUCCESS_MESSAGE_NAMES_ACTION_AND_OBJECT — Write "Invoice 1042 sent to anna@example.com".
Wrong: show a bare "Success!". Users cannot tell whether the right thing happened, so they check by hand or repeat the action.
Check: each success message names its object.

LOADING_TEXT_SAYS_WHAT_AND_HOW_FAR — Write "Uploading 3 of 12 photos" for waits over a few seconds; past 10 seconds, show percent done.
Wrong: show "Loading…" for twenty seconds. It looks the same as a hang.
Check: no long wait shows only "Loading…".

UI_TEXT_AT_READING_AGE_NINE — Use short common words and one idea per sentence; GOV.UK writes for this level.
Wrong: write long technical sentences for experts. Specialists also read plain text faster.
Check: a readability tool, such as Hemingway or a Flesch score, confirms the level.

# Output Shape

WEAK_UI_TEXT_REWRITE_PAIRS — Each rewrite names the action or the problem and the next step, as below.
Wrong: soften the old text with "Oops" or "please". It still gives no next step.
Check: changed text has the shape of the right side.

```text
"Submit"                          -> "Create account"
"Error"                           -> "Card declined. Use another card or contact your bank."
"No data"                         -> "No invoices yet. Create your first invoice." [Create invoice]
"Are you sure? [Yes] [No]"        -> "Delete project 'Atlas'? This removes 32 files. [Delete] [Cancel]"
"Oops! We couldn't save :("       -> "Changes not saved. Check your connection and try again."
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
