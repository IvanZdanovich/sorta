# Rule point reason tests and blind spot passes

REASON_WRITTEN_AS_A_CLAIM_THAT_A_RUN_CAN_BREAK — Write "this works because M", then what must happen if M is true.
Wrong: "because it is safer". No result could show that to be false, so nothing is tested.
Check: the claim names what a tool, a machine, or a person does, and a result that would refute it.

WRONG_LINE_RUN_TO_SEE_ITS_STATED_RESULT — Do the wrong move yourself, in a throwaway folder or container.
Wrong: trust a `Wrong:` line that sounds right. One said a glob on the `paths:` line stops a rule from loading; it loaded in 9 of 9 runs.
Check: the stated result was seen, or the docs state it. If neither, the point is changed or dropped.

CASE_INSIDE_THE_WORDING_WITHOUT_THE_REASON_NARROWS_THE_POINT — Find a case the point covers where M does not happen.
Wrong: keep the wide wording. "Never use `ALTER COLUMN TYPE`, it rewrites the table" also bans `varchar(50)` to `text`, which rewrites nothing.
Check: such a case was tried, and the point now names the condition under which it holds.

CASE_OUTSIDE_THE_WORDING_WITH_THE_REASON_WIDENS_THE_POINT — Ask what else sets M off.
Wrong: stop at the known trigger. A rule on volatile defaults missed identity and stored generated columns, which rewrite the table too.
Check: at least one other trigger was tried, and the key names the cause and not one trigger.

TWO_POINTS_TRIED_TOGETHER_IF_ONE_LIMITS_WHAT_THE_OTHER_NEEDS — Compare the reasons: a time limit and a wait, a cache and a fresh value.
Wrong: test each alone. A 5-second lock limit plus a concurrent index build, which must wait, left an unusable index.
Check: for each point that limits time, access, or size, the points that need more of it were tried with it.

LINTER_AND_TOOL_ADVICE_TESTED_LIKE_ANY_OTHER_POINT — A tool's suggestion rests on a reason of its own.
Wrong: tell agents to clear every warning. A linter asked for `IF NOT EXISTS`, and the retry then reported success on a broken index.
Check: each suggested fix the unit relies on was run once in the failing case.

VERDICT_KEEP_NARROW_WIDEN_REPLACE_OR_DROP_PER_POINT — Replace when another move removes the cause itself.
Wrong: add a `Why:` line and call the point checked. The reader gets a longer point that is still wrong.
Check: each tested point has a verdict and the case that decided it, and each surprise on the way became a new lead.

RISKIEST_POINTS_TESTED_FIRST_REST_MARKED_UNTESTED — Start where a wrong point loses data, blocks users, or silently does nothing.
Wrong: test in file order. The time runs out on naming advice, and the claim that can stop a database stays untested.
Check: the list of untested points was given to the user.

FIX_COMMITS_ON_MATCHED_FILES_READ_FOR_MISSING_POINTS — Run `git log --oneline -i --grep=fix --grep=revert -- <glob>` and read the repeated ones.
Wrong: write only what you remember. The mistake this team repairs every month is not in the rule.
Check: each kind of fix that appears twice is a point, a lint rule, or was dropped for a stated reason.
Why: a file's history holds the failures of this project, which no public source lists.

UNGUIDED_EDIT_OF_A_MATCHED_FILE_READ_FOR_MISTAKES — Have three fresh sessions without the rule each edit or write one such file.
Wrong: ask the model what it gets wrong. All four Node images it wrote let npm install scripts run, and none of its 18 lists said so.
Check: each mistake in the outputs is a point, or was dropped for a stated reason.
Why: a model does not list a habit that it does not see as a mistake.

FRESH_SESSION_ASKED_WHAT_THE_DRAFT_RULE_MISSES — Give it the draft and one matched file; skip it when a study report lists its passes.
Wrong: reread your own draft. A first list held only 83 of 180 known mistakes, and nothing in it showed the gap.
Check: each item it adds was confirmed in the docs or a run, or was dropped.
Why: an author cannot notice a missing point by reading the points that are there.

TOOL_CHANGELOG_READ_FOR_CHANGED_KEYS_AND_DEFAULTS — Read from the version the model knows to the version the repo pins.
Wrong: draft from memory. Plain lists held no item about a new release in 180.
Check: you can name the newest release read for each tool the rule names.
Why: the model's memory ends at its training date.
