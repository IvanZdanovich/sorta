# Modern finish: greys, edges, shadows, icons, and states

NEUTRALS_8_TO_10_STEPS_WITH_SLIGHT_HUE — Choose them in OKLCH or LCH; the count is the Refactoring UI advice.
Wrong: use one flat mid-grey as the page ground. White sheets then look dirty, and the page looks like an old office form.
Check: the ground is white, near-white, near-black, or a chosen colour, and the neutrals form one scale.

TEXT_NEAR_BLACK_IN_THREE_STRENGTHS — One for headings, one for text, and one for secondary text, all at 4.5:1 or more.
Wrong: set all text in one dark colour. Only size is left to show what matters.
Check: each screen shows at least two strengths, and the weakest was measured.

DECORATIVE_EDGE_IS_1PX_AT_6_TO_12_PERCENT_INK — The range is a starting point; an edge that alone shows an input or a control still needs 3:1.
Wrong: draw a 1.5-pixel mid-grey outline around every card, button, and field. The eye sees a grid of boxes before any content.
Check: at arm's length you see groups, not lines, and each input can still be found.

SHADOW_2_OR_3_LAYERS_TINTED_LOW_ALPHA — One tight layer for contact and one wide layer for height, in the hue of the ground.
Wrong: use one black shadow at 20% or more. It looks like a smudge.
Check: each raised surface has at least two layers.
Why: Attio's card in January 2027 was `0 0 1px 1px rgb(0 22 62/.01), 0 4px 12px -1px rgb(0 22 62/.04), 0 1px 3px -1px rgb(0 22 62/.18)`.

DEPTH_IN_THREE_LEVELS_GROUND_SURFACE_FLOATING — Menus, dialogs, and floating labels are the only parts on the third level.
Wrong: keep everything on one level. Nothing looks touchable, and the page reads as a printout.
Check: each surface belongs to one of the three, and each level has its own shadow.

DRAWN_OBJECT_HAS_LIGHT_EDGE_GRADIENT_AND_SHADOW — Use one light direction, a gradient between two near tones, and a light top edge.
Wrong: draw a flat rectangle with an icon. It looks like a placeholder.
Check: each drawn object has all three, and every light comes from the same side.

GALLERY_ITEM_HAS_OWN_PICTURE_AND_COLOR — People find an item again by its picture before they read its name.
Wrong: list templates or products as equal rows of text with two buttons. Nobody can scan them.
Check: with the titles hidden, you can still tell neighbouring items apart.

ICONS_BESIDE_ACTIONS_ONE_SET_15_TO_20PX — Use line icons whose stroke matches the text weight; the label stays.
Wrong: leave every action as text only, or remove the labels. The first looks bare, and the second lowered usability in Google's studies.
Check: each main action has an icon and a word.

CONTROL_HAS_HOVER_PRESSED_FOCUS_AND_BUSY_LOOK — Change the surface or the shadow within about 150 ms; this is a starting point.
Wrong: change only the cursor. The page feels dead under the hand.
Check: a screenshot of each of the four states differs from the resting one.

ONE_DARK_OR_STRONG_BUTTON_OTHERS_SOFT — Secondary actions use a soft fill or a faint edge, and links in menus have no underline.
Wrong: give all buttons the same outline. The reader meets six equal choices.
Check: at quarter size, one button stands out on each screen.

OVERLAY_COVERS_NO_TEXT_AND_GLOW_HAS_NO_CUT_EDGE — Look at each floating label, tilted object, and gradient at full size.
Wrong: trust the small screenshot. A floating label hid a contract line, and a glow ended in a straight edge.
Check: every line of text is readable, and no gradient ends before it has faded out.

SPACE_WITHIN_GROUP_SMALLER_THAN_BETWEEN_GROUPS — Closeness shows what belongs together before any border does; put more space above a heading than below it.
Wrong: use one gap everywhere, then add boxes to separate things. The page is full of frames.
Check: each heading sits nearer to its own text than to the section before it.

NO_LABEL_ABOVE_HEADING_OR_01_02_03_WITHOUT_ORDER — A small capital label over each heading and numbered sections are the commonest template signs.
Wrong: write "FEATURES" above a heading that already says so. The reader reads one more line and learns nothing.
Check: each label adds a fact, and each number marks a real sequence.
