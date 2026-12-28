# LLM tool, prompt injection, and agent threats

LLM_TOOL_USABLE_BY_ANYONE_WHOSE_TEXT_IT_READS — This includes retrieved documents; require confirmation for writes.
Wrong: count only the signed-in user. Text in a document gives the tool the attacker's instructions and the app's permissions.
Check: each LLM-callable tool lists who can influence its input and what it can write.
Why: OWASP's 2025 LLM Top 10 ranks prompt injection first and excessive agency sixth.

TOOL_AND_RETRIEVAL_RUN_WITH_CALLER_IDENTITY — The data layer enforces permissions; filter the vector search by tenant before the query.
Wrong: use a service account and write the user id into the prompt. A persuaded model can read any tenant.
Check: no tool uses a service account for user data.

MODEL_OUTPUT_IMAGES_ONLY_FROM_OWN_HOSTS — Set the CSP img-src to the same list.
Wrong: rely on sanitizing. A markdown image with data in its URL still sends a request.
Check: the chat page sets a CSP img-src and renders no image from a host outside the allowlist.
Why: in Chromium 156, the CSP gave 0 requests. markdown-it 14.1.0 (html off) and DOMPurify 3.2.6 defaults let it through.

AGENT_TURN_AND_USER_STEPS_TOKENS_SPEND_CAPPED — A long task may be refused.
Wrong: set no cap. A prompt that induces endless tool calls exhausts the budget before any alert fires.
Check: each of the three has a limit.
Why: OWASP lists unbounded consumption as LLM10:2025; no published measurement of cap values exists.

TOOL_SERVER_PINNED_BY_VERSION_AND_HASH — Do it for every tool server an agent starts.
Wrong: run a command such as npx with an unpinned package. It fetches whatever is newest at each start.
Check: no start command fetches the newest package.
Why: pytm 1.4.0 added an agent threat for untrusted tool launch settings.
