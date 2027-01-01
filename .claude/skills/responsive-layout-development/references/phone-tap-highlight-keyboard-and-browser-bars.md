# Phone browsers: taps, keyboard, and browser bars

TAP_HIGHLIGHT_REMOVED_ONLY_WHERE_ACTIVE_STYLE_EXISTS — The grey flash from `-webkit-tap-highlight-color` is the browser's only sign of a tap.
Wrong: set it to `transparent` on `html` alone. The property is inherited, so every link and button stops reacting.
Check: each tappable element without the flash changes its look under `:active`.

USER_SELECT_NONE_ON_CONTROLS_NEVER_ON_BODY — It stops a long press from selecting a button's label; add `-webkit-user-select` for Safari before 27.3.
Wrong: set it on `body` for an app-like feel. Nobody can copy an order number or an error message.
Check: a long press on text content still selects it.

TOUCH_ACTION_MANIPULATION_ON_REPEATED_TAP_BUTTONS — It turns off double-tap zoom for that element and keeps pinch zoom.
Wrong: leave it off a "+" button. Two quick taps can zoom the page instead of adding two.
Check: each stepper and keypad button sets it.

INTERACTIVE_WIDGET_RESIZES_CONTENT_FOR_BOTTOM_INPUT — This viewport setting makes the page shorter when the keyboard opens; Safari has it only since 27.3.
Wrong: fix a chat input to the bottom and stop there. By default the page keeps its height, and the keyboard covers the input.
Check: the focused bottom input is visible on Android and on the oldest iOS you support.
Why: for older Safari, move the input by the height of `window.visualViewport`.

BROWSER_BAR_COLOR_FROM_PAGE_BACKGROUND_NOT_THEME_COLOR — Since version 26, Safari uses `theme-color` only for installed web apps.
Wrong: trust the `theme-color` tag alone. Visitors on iPhones see a bar that does not match the page.
Check: the `html` background matches the top of the page in light and in dark mode.
Why: Chrome on Android still reads the tag, so keep one for each `prefers-color-scheme`.

OVERSCROLL_NONE_ONLY_ON_FULL_SCREEN_APP_SHELL — It turns off pull-to-refresh, which people use on normal pages.
Wrong: copy `html { overscroll-behavior: none; }` into every project. Readers can no longer pull to reload an article.
Check: only a page with its own drag or scroll areas sets it on the root.

FIXED_BOTTOM_BAR_HEIGHT_ADDED_TO_PAGE_END — Reserve the bar's height plus `env(safe-area-inset-bottom)` as padding below the content.
Wrong: leave the content as it was. The last row and its button stay under the bar.
Check: scrolled to the end, the last element is fully above the bar.

SIDEWAYS_SCROLL_STRIP_UNDER_HALF_OF_SCREEN_HEIGHT — A thumb needs room outside the strip to scroll the page; half is a starting point.
Wrong: use a carousel of tall cards. People who try to scroll down move it sideways or open a card by mistake.
Check: each strip takes less than half of the height of a 667-pixel screen.

TAPS_KEYBOARD_AND_BARS_CHECKED_ON_REAL_PHONE — Desktop device emulation has no software keyboard and no moving browser bar.
Wrong: call it done from the emulator. A covered input and a wrong bar colour both pass there.
Check: the report names the phone and browser used, or says that nobody checked it on one.
