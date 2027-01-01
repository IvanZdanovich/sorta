# Tool screens: density, colour, and familiar controls

TOOL_SCREEN_USES_FAMILIAR_CONTROLS_NOT_NEW_ONES — People come to finish a task, and a known pattern needs no learning.
Wrong: invent a round menu or a custom scrollbar for character. Each user stops to work out how it behaves.
Check: navigation, tables, tabs, and form fields behave as they do in other tools of this kind.

HEADINGS_FIXED_REM_NOT_FLUID_IN_TOOL_SCREEN — Neighbouring steps that differ by about 1.125 to 1.2 times are a starting point.
Wrong: size panel headings with `clamp()` and `vw`. The heading follows the window, although its panel stays narrow.
Check: no heading inside an app panel uses a viewport unit.

DENSITY_FOLLOWS_HOW_OFTEN_SCREEN_IS_USED — A screen used all day can hold more rows than one seen once a month.
Wrong: give a support queue the spacing of a landing page. Staff see six rows and scroll all day.
Check: the main table shows enough rows for the usual task without scrolling at the user's window size.

STATUS_COLOR_NEVER_USED_AS_DECORATION — In a tool, red, amber, and green carry meaning.
Wrong: use green as a chart colour beside green "paid" labels. Readers take the bars for a status.
Check: each status colour appears only with its status, together with a word or an icon.

BIG_NUMBER_CARD_SHOWS_PERIOD_AND_COMPARISON — A number alone does not say if it is good.
Wrong: open the dashboard with four cards such as "1,284 users". Nobody can act on them.
Check: each headline number names its period and what it is compared with, or it is removed.

LABEL_AND_UNIT_12PX_OR_MORE_BESIDE_EACH_VALUE — Use the size of normal reading text for labels, not tiny grey capitals.
Wrong: set labels in 10-pixel grey capitals. On a normal office screen, people lean in to read them.
Check: each value has its label and unit beside it, at 12 pixels or more.

NO_PAGE_LOAD_ANIMATION_IN_TOOL_SCREEN — People open a tool many times a day and wait for each entrance; this is a practitioner default.
Wrong: fade in the cards one after another. The last number arrives half a second late on every visit.
Check: content appears as soon as its data is ready.
