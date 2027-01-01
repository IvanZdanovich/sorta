# Type scale, font loading, corners, and depth

ONE_OR_TWO_FAMILIES_CLEARLY_DIFFERENT — Two are worth it only when each has its own job, such as headlines and text.
Wrong: pair two similar sans-serif fonts. It reads as a mistake, and each family adds a download.
Check: a reader can tell the two families apart in a screenshot.

TYPE_SCALE_5_TO_7_SIZES_WITH_LINE_HEIGHT — Fix the size, line height, and weight of each role together; the count is a starting point.
Wrong: choose a size at each heading. The page ends with 14, 15, 16, and 17 pixels, which look like errors.
Check: every `font-size` in the CSS is one of the scale's values.

BODY_TEXT_MAX_75_CHARACTERS_PER_LINE — Set `max-width: 65ch`; WCAG 1.4.8 (level AAA) names 80 as the limit.
Wrong: let a paragraph fill a 1440-pixel window. The eye loses the start of the next line.
Check: the longest line of body text holds at most 75 characters.

TEXT_WRAP_BALANCE_ON_HEADINGS_PRETTY_ON_PARAGRAPHS — `balance` evens the lines of a short text, and `pretty` avoids one lonely last word.
Wrong: break a headline with `<br>`. It looks right on a desktop and leaves a one-word line on a phone.
Check: no headline holds a `<br>` that applies at every width.
Why: MDN says `balance` works only on short blocks, up to 6 lines in Chromium and 10 in Firefox.

EVERY_USED_WEIGHT_AND_ITALIC_HAS_LOADED_FONT_FILE — The browser fakes a missing one by thickening or slanting the letters.
Wrong: load only weight 400 and set headings to 700. Letters look smeared, and nothing in the console says so.
Check: each `font-weight` and `font-style` in use has an `@font-face` that covers it.

OUTER_RADIUS_IS_INNER_RADIUS_PLUS_PADDING — A card with 8 pixels of padding around a 12-pixel corner needs a 20-pixel corner.
Wrong: use one radius for both. The gap is wider at the corners than along the sides.
Check: for each rounded box inside a rounded box, the sum is right, or the padding is over 24 pixels.
Cost: past about 24 pixels of padding the two read as separate shapes, so the sum no longer matters.

DEPTH_BY_SHADOW_OR_BORDER_OR_TINT_ONE_METHOD — Pick one way to show that a surface is raised; a faint 1-pixel ring counts as part of its shadow.
Wrong: give each card a strong border, a shadow, and a tint. Every box asks for attention.
Check: raised surfaces of one kind use one method across the page.

SHADOW_REPLACED_BY_LIGHTER_SURFACE_IN_DARK_THEME — A dark shadow cannot be seen on a dark background.
Wrong: keep the light theme's shadows. Menus and dialogs melt into the page.
Check: in the dark theme, each raised surface differs from the page in lightness or has an edge.

SECONDARY_TEXT_ON_COLOR_TAKES_THAT_HUE — Mix the text colour with the background's hue, then measure the contrast.
Wrong: put neutral grey on a green panel. It looks dirty and often falls under 4.5:1.
Check: no neutral grey text sits on a coloured surface.

ICONS_FROM_ONE_SET_NOT_EMOJI — Emoji look different on each system and ignore your text colour.
Wrong: use emoji as feature icons. The page looks different on Windows and on a Mac.
Check: all icons share one set and stroke, and take their colour from `currentColor`.
