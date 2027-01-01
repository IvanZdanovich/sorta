# Skill point reason tests and blind spot passes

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

MISSING_POINTS_SOUGHT_IN_FRESH_SESSIONS_BEFORE_SCREEN — Skip this only when a study report lists its own blind spot passes.
Wrong: screen only what you already have. A first list held 83 of 180 known mistakes, and screening can only remove.
Check: you have a list from a session that never saw yours, and one from a session asked what yours misses.
Why: an author cannot notice a missing point by reading the points that are there.

UNGUIDED_AGENT_OUTPUT_READ_FOR_MISTAKES_NO_LIST_NAMES — Run three real tasks of the skill in fresh sessions without it.
Wrong: ask the model what it gets wrong. All four Node images it wrote let npm install scripts run, and none of its 18 lists said so.
Check: each mistake in the outputs is a point, or was dropped for a stated reason.
Why: a model does not list a habit that it does not see as a mistake.

CHANGELOG_ISSUES_AND_FIX_COMMITS_SEARCHED_FOR_NEW_POINTS — Read those of each tool the skill names, and `git log -i --grep=fix` of the project.
Wrong: draft from memory. Plain lists held no item about a new release in 180.
Check: you can name the newest release read for each tool.
Why: the model's memory ends at its training date, and it never held your project's history.

FAILURE_WITH_SKILL_LOADED_IS_MISSING_UNREAD_OR_UNCLEAR_POINT — Add a point only for the first; fix the routing or the wording for the others.
Wrong: add a point after every failure. The skill grows, and the point that was already there stays unread.
Check: each point added after release names the failed run, and that the skill held no point for it.
Why: the three failures look the same in the output, and only the session shows which file was opened.

GAPS_LEFT_IN_SKILL_TOLD_TO_USER_WHEN_HANDING_OVER — Name the passes that ran and the parts of the subject nobody checked.
Wrong: hand it over as complete. After a first list and five more passes in one trial, 61 of 180 known mistakes were still missing.
Check: the closing message names the passes and at least one unchecked part, or says why there is none.
Why: a reader takes silence as coverage.
