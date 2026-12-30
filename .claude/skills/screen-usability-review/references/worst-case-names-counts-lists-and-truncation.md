# Worst-case names, counts, lists, and truncation

WORST_VALUE_IS_PLAUSIBLE_OR_THE_SCHEMA_LIMIT — Take it from real naming habits, or from the length that the form, API, or database column allows.
Wrong: type 5,000 letters "a". The designer answers that it never happens, and stops reading.
Check: each test value has a source: a believable person or the limit in the schema.

WORST_DATA_ENTERS_BY_FIXTURE_NOT_EDITED_MARKUP — Switch the mock or the API stub, for example with `?data=worst` in development only.
Wrong: edit the text in the browser. You test your edit, and the next reviewer cannot repeat it.
Check: one switch shows the demo data and the worst data, and production does not have it.

COUNT_SHOWN_AT_0_1_AND_1000 — One and zero break the grammar, and a thousand breaks the width.
Wrong: test only "12 members". Users then see "1 members" and "1284".
Check: each count was seen at 0, 1, and over 1,000, with the right word form and separators.

ROW_SEEN_WITH_EVERY_OPTIONAL_FIELD_MISSING — Real people have no photo, no job title, and sometimes a one-letter name.
Wrong: use complete demo profiles. Production shows a lonely dash, an empty line, or a broken image icon.
Check: one row in the test data has only the required fields.

INITIALS_BY_INTL_SEGMENTER_NOT_FIRST_INDEX — `Intl.Segmenter` splits text into the characters people see.
Wrong: take `name[0]`. For a name that starts with an emoji, it returns half a character, shown as a question-mark box.
Check: avatars are right for a name with an emoji, one word, and a suffix such as "III".

FILE_NAME_AND_EMAIL_CUT_IN_MIDDLE_IF_ENDS_DIFFER — Many files share a beginning, and their ends tell them apart.
Wrong: cut `report-2026-final-v11.pdf` and `report-2026-final-v12.pdf` at the end. Both show `report-2026-fi…`.
Check: two values that differ only at the end look different in the list.

AMOUNT_DATE_AND_COUNT_NEVER_CUT — A shortened number is a wrong number.
Wrong: let a narrow column show "1,28…". The reader guesses the amount.
Check: at the narrowest width, every amount and date is complete.

CUT_TEXT_READABLE_BY_TOUCH_AND_KEYBOARD — Open the full text by a tap, a wrap, or a detail view.
Wrong: rely on the `title` attribute. It needs a mouse, so phone and keyboard users never see the rest.
Check: the full value can be reached without a mouse.
