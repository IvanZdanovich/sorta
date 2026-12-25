---
name: ux-writing
description: Use when writing or reviewing interface text in a web or mobile app - button and link labels, error and empty-state messages, alerts and confirmation dialogs, toasts, or headings. Not for translation setup; use app-localization.
---

# Intent

Produce interface text that tells users what happened and what to do, in few plain words, with one term per concept and the platform's capitalization.
When entries conflict or none applies, choose the wording a stressed first-time user understands at a glance.

# Reasoning Principles

LABEL_BUTTONS_WITH_OUTCOME_VERBS — Label buttons and links with the verb of what they do, such as "Send invoice" or "Delete project", never "Submit", "OK", or "Click here".
Apple's guidelines say a verb is almost always best and that "Send" beats "Let's do it!". If you use a generic label, users must read the surrounding text to learn what happens. The cost is a label per action.

WRITE_PROBLEM_AND_NEXT_STEP — Write each error as what went wrong and what the user can do, in plain words.
NN/g's guidelines ask for the specific problem and a constructive next step, with codes hidden unless they help diagnosis. If you write "Something went wrong", the user is stuck. The cost is knowing the failure well enough to describe it.

KEEP_ERRORS_BLAMELESS — Keep error text free of blame, jokes, and words like "invalid" or "incorrect".
"Enter a date in the future" works better than "Invalid date". If you use jokes or blaming words, humour goes stale on a repeated error, as NN/g notes, and users feel at fault. Following this costs nothing.

USE_ALERTS_FOR_DECISIONS — Use a modal alert only when the user must decide something now, and inline text or a toast otherwise.
Apple's guidelines advise against alerts that only inform and against alerts for common actions that can be undone. If you show needless alerts, each one trains users to dismiss the next one unread. The cost is designing an undo for destructive actions.

TITLE_ALERTS_WITH_WHAT_HAPPENED — Title an alert with what happened, and name its buttons for their actions, never "Yes" and "No".
Apple says to avoid titles like "Error" or "Error 329347 occurred", to use "Cancel" for cancelling, and to mark destructive actions with the destructive style. "Discard draft?" with "Discard" and "Keep editing" needs no body text. Following this costs nothing.

FILL_EMPTY_STATES — Fill every empty state with its status, what the area is for, and a button for the next step.
NN/g warns that a blank container leaves users unsure whether the app is loading, broken, or empty. Show a progress indicator while loading. If you show "No records" then, it is wrong seconds later. The cost is copy and a call to action per empty area.

WRITE_MESSAGES_WITHOUT_WE — Write system messages without "we", such as "Unable to load messages" instead of "We're having trouble".
Naming the thing that failed is shorter and clearer. If you write "we", readers cannot tell who it is, especially in errors, as Apple's guidelines note. Following this costs nothing.

KEEP_ONE_TERM_PER_CONCEPT — Keep one term for each concept across the app, recorded in a short word list.
Apple recommends a list of common terms. If you call the same thing "workspace", "team", and "organization" on different screens, users think they are different things. The cost is maintaining the list.

FOLLOW_PLATFORM_CAPITALIZATION — Follow the platform's capitalization: title-style for iOS alert buttons, sentence-style for most other labels and headings.
Apple uses title-style capitalization for alert button titles, and Microsoft's style guide uses sentence-style for UI labels, buttons, and headings. If you mix styles in one screen, it looks careless. The cost is checking per platform.

FRONT_LOAD_KEY_WORDS — Front-load labels, list items, and notifications with the words that tell them apart, such as "Invoice 1042 paid".
NN/g's eye-tracking work found that people scanning lists often read only the first two words of each line. Push notifications are also cut off after a short preview. If you write "Your payment for invoice 1042 has been received", lines starting with "Your" or "The" look identical to a scanning eye. Following this costs nothing.

WRITE_NUMBERS_AS_NUMERALS — Write numbers as numerals, such as "3 files" and "2 minutes", even below ten.
NN/g recommends numerals in interface text because they stand out when users scan, and they need no translation of number words. If you write "three", it blends into words. The cost is breaking a print style rule.

LABEL_TOGGLES_WITH_ON_STATE — Label a toggle or checkbox with the setting it controls when on, such as "Email me about new comments", never a negative.
NN/g's toggle guidance also says a toggle takes effect at once, so use a checkbox when changes wait for a Save button. If you write a negative label, "on" means "off", and users must solve a double negative before acting. Following this costs nothing.

KEEP_TEXT_SCENT_ACROSS_STEPS — Keep the words of a link or button in the title and the main button of the screen it opens.
Matching words act as a trail through the flow. If a "Close account" link opens "Membership settings" with a "Continue" button, users doubt they arrived at the right place. The cost is aligning text across screens owned by different teams.

KEEP_ACTION_TOASTS_VISIBLE — Keep a toast or snackbar that holds an action, such as Undo, on screen until the user dismisses it or moves on.
WCAG 2.2.1 Timing Adjustable addresses the time users need. If a message with a button dismisses itself, screen-reader and slow users have no time to reach it. A message that vanishes in 4 seconds also leaves no trace to reread. The cost is one more visible element.

WRITE_SPECIFIC_PURPOSE_STRINGS — Write each iOS permission purpose string as the specific feature and benefit, such as "Scan receipts to add expenses".
`NSCameraUsageDescription` and similar strings appear in the system alert. If you write "This app needs camera access", Apple's App Review guideline 5.1.1 rejects such vague purposes. Users also deny prompts they cannot connect to a feature. The cost is one string per permission.

CONFIRM_SUCCESS_WITH_SPECIFICS — Confirm a completed action with what happened to which object, such as "Invoice 1042 sent to anna@example.com".
The specific message also doubles as a receipt. If you show a bare "Success!", users cannot tell whether the right thing happened, so they check by hand or repeat the action. Following this costs a template with variables.

SHOW_PROGRESS_IN_LOADING_TEXT — Show what is happening and how far in loading text, such as "Uploading 3 of 12 photos", for waits longer than a few seconds.
A count lets users decide whether to wait, and NN/g's response-time limits call for a percent-done indicator past 10 seconds. If you show "Loading…" for twenty seconds, it looks the same as a hang. The cost is progress events from the work.

AIM_FOR_READING_AGE_NINE — Aim interface and help text at a reading age of about nine, with short common words and one idea per sentence.
GOV.UK writes for this level because it serves every user, including experts under stress. Specialists also read plain text faster. Measure with a readability tool, such as Hemingway or a Flesch score. The cost is rewriting long or technical sentences.

# Output Shape

REWRITE_TEXT_LIKE_EXAMPLE — Rewrite weak interface text as the pairs below show.
Each rewrite names the action or the problem and the next step. The cost is a few more words in some cases.

```text
"Submit"                          -> "Create account"
"Error"                           -> "Card declined. Use another card or contact your bank."
"No data"                         -> "No invoices yet. Create your first invoice." [Create invoice]
"Are you sure? [Yes] [No]"        -> "Delete project 'Atlas'? This removes 32 files. [Delete] [Cancel]"
"Oops! We couldn't save :("       -> "Changes not saved. Check your connection and try again."
```

# Validation

LABEL_BUTTONS_WITH_OUTCOME_VERBS_CHECK — Confirm every changed button and link label names what happens after the click.
WRITE_PROBLEM_AND_NEXT_STEP_CHECK — Confirm every error message names the problem and a next step.
FILL_EMPTY_STATES_CHECK — Confirm every list or panel that can be empty shows status, purpose, and an action.
KEEP_ONE_TERM_PER_CONCEPT_CHECK — Confirm each concept uses one term across the changed screens.
LABEL_TOGGLES_WITH_ON_STATE_CHECK — Confirm no toggle or checkbox label contains "don't", "not", or "disable" phrased as the on state.
WRITE_SPECIFIC_PURPOSE_STRINGS_CHECK — Confirm every iOS usage-description string names a specific feature.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
