# Topic blind spot passes and coverage limits

A blind spot is a failure or a decision that belongs to the topic but is on no list yet. The counts below come from one trial: six first lists of 30 mistakes, scored against 180 known ones (two topics, three runs each).

SECOND_LIST_FROM_FRESH_SESSION_THAT_NEVER_SAW_THE_FIRST — Ask the same question again in a new session, then join both lists.
Wrong: trust one list. The first lists held 83 of the 180 known mistakes, and a second list added 16.
Check: the notes hold two lists from two sessions.
Why: one answer is a sample of what the model knows, and a session that saw the first list leans towards it.

WHAT_IS_MISSING_PASS_SEES_THE_FULL_LIST — Give the list, and ask for 30 items it does not hold.
Wrong: ask "is this list complete?". That invites a yes.
Check: the notes hold the items this pass added.
Why: the usual answers are already taken, so the model must go further. With the second list, this pass added 28 known mistakes.

ROLE_PASS_ASKS_OPERATOR_ATTACKER_NEWCOMER_AND_UPGRADER — For each role, ask what hurt them that the list does not name.
Wrong: ask only as the author. Plain lists held no item about a new release in 180, and the role pass held 20.
Check: the notes name each role and what it added.
Why: each role meets the system at another moment, such as an upgrade, an outage, or a first install.

SOURCE_PASS_READS_CHANGELOGS_AND_ISSUES_FOR_UNLISTED_ITEMS — After each page, search for what it names and the list does not.
Wrong: search only to confirm the list. You never meet Node 25 images without Corepack, or flags that k6 2.x removed.
Check: the notes name the changelog and issue tracker read for each pinned tool.
Why: the model's memory ends at its training date. In a published study of topic outlines, removing the follow-up questions cost more coverage than removing the roles.

UNGUIDED_AGENT_RUNS_REAL_TASKS_AND_ITS_OUTPUT_IS_READ — Use three different tasks and no guidance; one probe run can serve both this and striking topics.
Wrong: only ask the model what goes wrong. All four Node images it wrote let npm install scripts run, and none of its 18 lists said so.
Check: the notes list each mistake found in the outputs, with the line that makes it.
Why: a model does not list a habit that it does not see as a mistake.

TARGET_REPO_FIX_COMMITS_AND_REVIEWS_READ_FOR_LOCAL_FAILURES — Start with `git log --oneline -i --grep=fix --grep=revert`, when the unit serves known projects.
Wrong: study only public sources. The unit misses the failure this team keeps repairing.
Check: the notes list the repeated fixes, or say that no target project is known.
Why: a project's own limits and habits are written nowhere else.

COUNTER_SEARCH_FOR_WHEN_THE_ADVICE_FAILS — For each main recommendation, search for its failure, its removal, or its critics.
Wrong: search "benefits of X". Every result agrees, and the exception reaches the reader as a defect.
Check: each main recommendation names a case where it does not hold, or says that a search found none.
Why: the words of a query choose which side answers.

SWEEP_ITEM_IS_A_LEAD_UNTIL_A_SOURCE_OR_RUN_CONFIRMS_IT — Keep an item only when it is true and changes a decision of the unit.
Wrong: copy sweep items into the prompt as facts. Asked for 30 more, a model fills all 30 lines, whether or not 30 exist.
Check: each kept item names its source or run, and each dropped one has a reason.
Why: a request for more rewards new items over true ones.

TWO_LISTS_THAT_AGREE_DO_NOT_PROVE_COVERAGE — Judge coverage by which passes ran, never by how much they overlap.
Wrong: stop because the second list repeats the first. Overlap put the total at 15 to 19 mistakes, where 30 were known.
Check: no text claims that the topic is covered because lists agree.
Why: lists from one model share the same gaps, so they agree about what they both miss.

SWEEP_ENDS_WHEN_ALL_PASSES_RAN_AND_LAST_ADDED_NO_DECISION — Run each pass once; repeat one only when it still added a kept item.
Wrong: repeat until nothing new comes. A model can always name one more item.
Check: the notes hold a line for each pass: run or skipped with a reason, items added, items kept.
Why: new items never end, but the decisions the unit must make do.

REPORT_NAMES_PASSES_RUN_AND_WHERE_GAPS_REMAIN — List each pass, what it added, and the parts of the topic nobody ran or read.
Wrong: write "the topic is fully covered". After the first list and five more passes, 61 of the 180 known mistakes were still missing.
Check: the report has a blind spot section with both lists.
Why: a reader trusts silence as coverage, and only the researcher knows what was not looked at.
