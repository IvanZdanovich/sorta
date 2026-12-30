# Review steps and labels for deletable code

PUZZLING_CODE_EXPLAINED_THEN_DELETED — Look in the history and the callers.
Wrong: delete it unread. It takes a fix for a forgotten bug with it. If you keep it unread, it stays forever because nobody dares touch it.
Check: each deletion says why the code existed.

DELETE_UNUSED_THEN_INLINE_THEN_EXTRACT — The first two remove concepts, and the last adds one.
Wrong: extract first. The new structure is shaped around code that should have gone.
Check: no extraction came before the deletions.

REVIEW_STARTS_AT_FRAMEWORK_ENGINE_MANAGER_BASE — Start too at platforms, and at changes adding more files than behaviours.
Wrong: rely on size and complexity limits. It passes them, because each small piece looks simple alone.
Check: each such name was judged.

YAGNI_COMMENT_REPORTED_ONLY_IF_LIMIT_REACHED_OR_UNNAMED — A `yagni:` comment with a limit and an upgrade path records a decision; list them with `git grep -n "yagni:"`.
Wrong: report each marked shortcut as a defect. The author decided it already, and the one that has outgrown its limit is lost among them.
Check: each reported shortcut has passed its limit today, or its comment names no limit or no upgrade path.

FINDING_ONE_LINE_L_LABEL_WHAT_REPLACEMENT — Write `L<line>: <label> <what>. <replacement>.`, or `<file>:L<line>: ...` across files.
Wrong: write findings in prose. They become an essay about the code.
Check: each finding is one line.

LABEL_DELETE_STDLIB_NATIVE_YAGNI_INLINE_SHRINK — Each label has one meaning across every review.
Wrong: write `stdlib` with no replacement, or a label of your own. The reader cannot act on it.
Check: no finding has another label.
Why: `delete` is dead code. `stdlib` and `native` name the replacement. `yagni` is built for a need not here yet, `inline` is a one-case or forwarding abstraction, and `shrink` is the same logic in fewer lines.

REVIEW_ENDS_NET_LINES_OR_LEAN_ALREADY_SHIP — Use `net: -<N> lines possible`, or `Lean already. Ship.` when nothing can go.
Wrong: omit it. A careful pass cannot be told from one that looked at nothing.
Check: the last line is one of the two.
