# Time-ordered stream groups and deeply nested input

NESTED_INPUT_WALKED_WITH_LIST_STACK_NOT_RECURSION — CPython raises `RecursionError` at 1,000 frames by default.
Wrong: recurse over a partner's folders or replies. One deep file stops the whole job.
Check: Run nested input of 5,000 levels, and confirm it gives the right result.
Why: set a depth limit only where the format states it. `json.loads` also raises at a great depth, so catch it where you catch bad JSON.

STREAM_GROUP_CLOSED_WHEN_TIME_PASSES_ITS_LIMIT — Do not wait for its key to return; an `OrderedDict` ordered by last use finds idle ones.
Wrong: keep one open entry per client until that client comes back. Memory grows with every client that never does. One agent run of four did this.
Check: no stage over a long stream keeps an entry for a key that is finished.
Cost: groups come out in order of their end.
