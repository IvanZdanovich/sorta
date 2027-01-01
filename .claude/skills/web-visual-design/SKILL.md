---
name: web-visual-design
description: Use when choosing or changing how a web page or app looks - visual direction, colour palette, typefaces, spacing, hierarchy, a landing page, a redesign, or a page that looks generic or AI-generated. Not for token files or shared components; use react-design-system-development.
---

# Intent

Produce a page that looks as finished as the best current products for the same audience, with a picture or element of its own.
When entries conflict or none applies, follow the words of the brief first, then the choice that looks better beside the reference screenshots.

# Steps

FLOW: BRIEF → STUDY → SKETCH → PLAN → BUILD → COMPARE ↺ BUILD

BRIEF — Brief yourself in writing: the subject, the audience, the one job of the page, and every visual choice the user already made.
Done when each of the four is one line. Does the project already have a design that the user wants to keep? If yes, keep its fonts, colours, and shapes, and go from STUDY to BUILD. If not, continue with a new direction.

STUDY — Study strong current products with `references/reference-site-screenshots-and-measured-css-values.md`.
Done when you have looked at five or more screenshots, and written down what makes the best two look finished.

SKETCH — Sketch the main screen in three different directions, as rendered pages with real content.
Done when `THREE_RENDERED_DIRECTIONS_BEFORE_ONE_IS_BUILT` passes and one is chosen. Can the user answer now? If yes, show the three and recommend one. If not, choose the one that holds up best beside the references.

PLAN — Plan the chosen look in the shape shown in `# Output Shape`.
Done when each line has a value, and no line is a default from `DEFAULT_LOOK_USED_ONLY_IF_BRIEF_ASKS_FOR_IT`.

BUILD — Build from the plan, with `references/modern-finish-greys-edges-shadows-icons-and-states.md` and the type file below.
Done when each colour, size, and space in the CSS comes from the plan. Is the screen a tool that people work in all day? If yes, also follow `references/tool-screen-density-colour-and-familiar-controls.md`.

COMPARE — Compare screenshots at 390 and 1440 pixels wide with the two best references, in one picture.
Done when `PAGE_HOLDS_UP_BESIDE_TWO_REFERENCES_IN_ONE_IMAGE` passes at both widths. Return to BUILD for the weakest part first.

# References

Looking at current products and measuring their CSS: `references/reference-site-screenshots-and-measured-css-values.md`
Setting greys, borders, shadows, icons, and control states: `references/modern-finish-greys-edges-shadows-icons-and-states.md`
Setting type sizes, fonts, line length, corners, or shadows: `references/type-scale-font-loading-radius-and-depth.md`
Designing a dashboard, admin panel, settings page, or a table: `references/tool-screen-density-colour-and-familiar-controls.md`

# Reasoning Principles

BRIEF_WORDS_BEAT_YOUR_TASTE_AND_THIS_SKILL — A named colour, font, era, or reference stays, even when it is on the list of defaults.
Wrong: swap the cream background the client asked for, because it looks common. The client receives a page they did not order.
Check: every visual choice named in the brief is on the page.

PICTURE_AND_COLOR_FROM_SUBJECT_FINISH_FROM_REFERENCES — Learn spacing, depth, and detail from good products, and take the idea from your subject.
Wrong: skip the references to stay original. One such page had flat grey, thick outlines, and no picture, and its owner rejected it.
Check: the plan names what came from the subject, and what was learned from which reference.

DEFAULT_LOOK_USED_ONLY_IF_BRIEF_ASKS_FOR_IT — Generated pages gather around a few looks; Anthropic's own design skill lists them.
Wrong: use cream with a serif and terracotta, near-black with one acid accent, or equal rounded cards with purple gradients. Visitors take the page for a template.
Check: the page shows none of these unless the brief names it.
Why: each can be right for one brief, but generated pages use it whatever the subject is.

ONE_RICH_ELEMENT_THE_REST_QUIET_BUT_FINISHED — Quiet parts still get icons, soft depth, and hover states.
Wrong: read quiet as bare, and leave plain boxes and text. The page looks like an unstyled form.
Check: you can name the one element, and no other part looks like a browser default.

THREE_RENDERED_DIRECTIONS_BEFORE_ONE_IS_BUILT — They differ in layout, ground, and picture, not only in colour; three is a starting point.
Wrong: build the first idea on every screen. The owner can only accept or reject it, and five screens are thrown away.
Check: three screenshots of one screen exist, and each differs from the others in at least two of the three.

FIRST_SCREEN_HAS_PICTURE_OF_REAL_PRODUCT_OR_SUBJECT — Use a photo, a real screen, or a drawn object with light and depth.
Wrong: open with text, a field, and boxes, or a made-up dashboard. The page looks unfinished, or shows something that is not for sale.
Check: a stranger can say what is offered from the first screen, and its picture covers about a third of it.

NO_INVENTED_CUSTOMER_NUMBER_QUOTE_OR_LOGO — Mark a gap as a placeholder and list it for the user.
Wrong: fill the page with "10,000+ teams" and a quote from a person who does not exist. It ships, and it misleads buyers.
Check: each number, name, quote, and logo comes from the user or is visibly marked as a placeholder.

SECTION_SHAPE_FOLLOWS_CONTENT_NOT_CARD_GRID — Use a table to compare, steps for an order, and prose for an argument.
Wrong: put every section in three equal cards with an icon. Unequal content looks equal, so nothing leads.
Check: no two neighbouring sections repeat one layout unless their content is the same kind.

ACCENT_COLOR_ONLY_ON_ACTION_OR_SELECTED_STATE — This is a practitioner default for pages with one main action.
Wrong: use the accent on icons, borders, and labels too. The main button no longer stands out.
Check: at a glance, the strongest colour is on the main action.

REDESIGN_KEEPS_FACTS_FUNCTIONS_AND_URLS — A new look replaces style, not content.
Wrong: drop the price table because it does not fit the new layout. Customers and search engines lose a page they used.
Check: every fact, function, and link of the old page is on the new one, or the user agreed to remove it.

PAGE_HOLDS_UP_BESIDE_TWO_REFERENCES_IN_ONE_IMAGE — "Is anything broken?" is a separate question, and passing it does not make a page good.
Wrong: judge your page alone. A flat page passed its overflow and script-error checks, and was called ready.
Check: with all of them in one image, you can name no part where yours looks emptier, flatter, or older.
Why: studies find that models agree only partly with designers about beauty, so the user has the last word.

# Output Shape

DESIGN_PLAN_NAMES_VALUES_AND_THEIR_REASON — Keep it short enough to read in one minute, as below.
Wrong: write "modern, clean, and trustworthy". Any page fits it, so it settles nothing.
Check: each line holds a value that CSS can use and a reason from the subject.

```markdown
Subject: repair shop for film cameras. Audience: owners of old cameras. Job: book a repair.
Colour: paper #F7F7F4, ink #1C1D1B, engraving red #B3261E (only for "Book a repair")
Type: one condensed sans, as on lens barrels; 17/26 body, 56/58 headline
Layout: left-aligned, one wide photo per repair, prices in a plain table
Picture: exploded photo of a shutter that names each part, on the first screen
Finish: 1px ring at 8% ink, two soft shadows, corners 8 and 12, line icons at 1.7
Learned from: <reference 1>, small controls and much space; <reference 2>, product shown large
Rejected: cream with a serif, because any vintage shop would use it
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
PLAN_MATCHES_PAGE_CHECK — Confirm that the colours and typefaces in the final CSS are the ones in the plan.
BASIC_ACCESS_CHECK — Verify text contrast of 4.5:1, a visible keyboard focus, and no sideways scroll at 320 pixels.
