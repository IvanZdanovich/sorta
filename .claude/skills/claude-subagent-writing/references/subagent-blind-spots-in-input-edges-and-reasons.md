# Subagent blind spots in input, edges, and reasons

CALLER_SESSION_ASKED_TO_WRITE_TASK_MESSAGE_FROM_DESCRIPTION — Give a fresh session only the description, and compare its message with what the role needs.
Wrong: write the message yourself. You fill in the branch name without noticing, and real callers leave it out.
Check: every input the role needs is in that message, can be found by the agent, or is asked for in the description.
Why: the author knows the whole plan and cannot feel which part is missing.

AGENT_RUN_ON_EMPTY_WRONG_AND_OVERSIZED_INPUT — Send it a task with nothing to find, one outside its role, and one too big for its limits.
Wrong: test only the normal task. An agent sent to review an empty diff may invent a finding to report.
Check: for each of the three, the return says what happened and holds no made-up result.
Why: the body describes the normal case, so these cases show what was never decided.

BODY_LIMIT_STATES_ITS_CAUSE_FOR_CASES_IT_DOES_NOT_NAME — "Do not restart the service, because it holds the invoice run in memory" is one example.
Wrong: write "do not deploy" alone. On cases a rule's wording missed, agents chose right in 6 of 40 runs, against 37 with the cause.
Check: each limit in the body says what goes wrong when it is crossed.
Why: an agent cannot ask the caller what a limit is for.
