# Testing a point by the reason it should work

The reason is a tool for testing. It stays in the notes unless a reader needs it to decide a case.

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

FAILURE_TRACED_PAST_TRIGGER_TO_CHANGEABLE_CAUSE — Go behind the condition that triggers it, and stop at a cause the unit can change.
Wrong: stop at the trigger. The unit bans one form, and the same failure returns in another.
Check: every failure in the report names its trigger and the cause behind it, each with its own evidence tag.
Why: one trigger was a database query inside a loop, and the likely cause was that agents never see the query count. That led to a test that counts queries.

CAUSE_KEPT_ONLY_IF_ITS_CONTEXT_MATCHES_UNIT_TARGET — The context is the tool version, the AI model, the project size, and who did the work.
Wrong: keep a cause from another context. The unit guards against a failure its readers never meet.
Check: every kept cause names its context and why it fits the unit's target, and every dropped cause is listed with a reason.
Why: one study found that newer models already avoid a load-testing mistake that older advice blamed on agents.

REASON_TAGGED_APART_FROM_THE_RESULT_IT_EXPLAINS — A result can be measured while its reason is only inferred.
Wrong: give both one tag. A guess about the cause then reads as measured.
Check: each reason has its own evidence tag, and an inferred one says "likely".
Why: a measurement shows that something happens and rarely shows what makes it happen.
