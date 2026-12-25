---
name: threat-modeling
description: Use when designing or reviewing a feature, service, or integration that adds a trust boundary - new endpoints, external callers, file or webhook inputs, data stores, third-party services, or permissions - to tie each threat to a defence and a test. Not for writing security tests; use web-security-development.
---

# Intent

Produce a short threat list for a change, where every threat crossing a trust boundary has one response, an owner, and a test for each mitigation.
When entries conflict or none applies, choose the reading that names a concrete attacker and boundary over a generic checklist item.

# Steps

FLOW: SCOPE → DRAW → LIST → ANSWER → TRACK

SCOPE — Scope the change as `SCOPE_MODEL_TO_CHANGE` describes: what it adds or alters, who calls it, and what data it touches.
Done when the attacker types and the assets are named, and `CHOOSE_MODEL_OR_CHECKLIST` has picked a model or a checklist.

DRAW — Draw the diagram as `DRAW_FLOW_BEFORE_THREATS` describes.
Done when every crossing is visible, with callers, processes, and stores named, and each endpoint note says what it checks.

LIST — List threats with `WALK_STRIDE_PER_CROSSING`, then add domain abuse cases and the threat-class entries that match the change.
Done when each crossing has been walked and each threat names its attacker and target.

ANSWER — Answer each threat with one response, a rank, a fix cost, and for mitigations the test that guards them.
Done when no threat lacks a response or an owner.

TRACK — Track each mitigation and test as work in the same change or a linked issue.
Done when a reviewer can find every mitigation's test or issue from the threat list.

# Reasoning Principles

SCOPE_MODEL_TO_CHANGE — Scope each model to one change and one session, not to the whole system.
The Threat Modeling Manifesto asks for iterations over manageable parts, and OWASP A06:2025 ties modeling to refinement sessions. Practitioner consensus is about one hour per session, with no published measurement. If you model the whole system, it never finishes: trained students found only 1.8 valid threats per hour. The cost is that threats across features show only when a change touches them.

CHOOSE_MODEL_OR_CHECKLIST — Choose a model when a change adds a trust boundary, a new kind of data, or a new actor, and a checklist for other changes.
A new field on a caller-owned object needs only the object-access and writable-field entries below. This split is practitioner consensus with no published measurement. If you model every change, models get skipped; if you use a checklist for a new boundary, you miss the new flow. The cost is a judgment about what counts as new.

DRAW_FLOW_BEFORE_THREATS — Draw the data flow with its trust boundaries before listing any threat.
OWASP calls data flow diagrams the most common model, and trust boundaries "often mark likely attack points". If you list threats without the diagram, you cover the parts that were easy to think of. The cost is a small diagram, which text in a code block can hold.

WALK_INTERNET_REACHABLE_FLOWS — Walk the flows that the internet can reach before the internal flows.
The 2026 Verizon DBIR (incidents to 31 October 2025) shows exploited vulnerabilities as the top entry route at 31% of breaches, up from 20%, with stolen credentials at 13%. Third-party involvement rose from 30% to 48%. The cost is that insider paths come second.

CHOOSE_STRIDE_AS_BASE_METHOD — Choose STRIDE per crossing as the base method, and add a LINDDUN privacy pass only when the change holds personal data.
Three seeded systems, each with 12 known flaws, went to one AI analyst per method from short notes. STRIDE reported 36 of 36, attack trees 33, and LINDDUN 27, missing 5 of 12 non-privacy flaws on the SaaS system. One run each, so treat the gap as a default.

WALK_STRIDE_PER_CROSSING — Walk the six STRIDE prompts once for each flow that crosses a trust boundary, and skip the separate per-element pass.
A replication with 45 students found no significant difference in precision or productivity between per-element and per-interaction STRIDE. On the three seeded systems, per-flow needs 48, 54, and 48 prompts against 68, 64, and 65 per element. The cost is that an element with no crossing flow gets no pass.

ADD_DOMAIN_ABUSE_CASES — Add abuse cases from the product's own domain after STRIDE, such as refund fraud, invite spam, or quota bypass.
Business-logic abuse fits no STRIDE prompt well. If you stop at STRIDE, you can miss much: in a three-year study, teams using it overlooked 64 to 69% of the threats. Also, 19 to 24% of the threats they did report were wrong. The cost is a conversation with someone who knows how users misuse the product.

ASSUME_WEAK_CHECK_IF_UNSTATED — Assume the common weak version of any check the design does not describe, write its threat labelled assumed, and ask the author.
From notes that listed only endpoint names, the analyst still reported all 36 seeded flaws, and 333 of 388 findings carried the label. If you leave out the label, a guess reads as a fact. The cost is one question per assumed check.

ANSWER_EACH_THREAT_ONCE — Answer each threat with exactly one response: mitigate, eliminate, transfer, or accept.
OWASP lists these four, and transfer and accept need a named owner for the risk that remains. If a threat gets no response, it stays open in silence. The cost is a decision per threat.

RANK_BY_IMPACT_AND_LIKELIHOOD — Rank threats high, medium, or low by impact and likelihood, and write the fix cost beside each.
OWASP notes that both factors are hard to estimate and that their product ignores the effort to fix. Microsoft dropped DREAD scores after the scores disagreed between raters. A cheap fix to a medium threat can go first. The cost is a rough estimate per threat.

NAME_TEST_PER_MITIGATION — Name, for every mitigation, the test that fails when the mitigation is removed.
In one seeded web service, the project's own tests caught 16 of 16 removed defences, and scanners caught 2. If a mitigation has no test, it can disappear in a later edit unseen. The cost is one test per mitigation.

ADD_DETECTION_FOR_ACCEPTED_RISK — Add a log line or alert for every threat marked accept or transfer.
OWASP lists logging and alerting failures as its own 2025 category, A09, though no published measurement of alert value per threat exists. If you accept a risk with no signal, nobody will see it being used. The cost is an alert someone must read.

UPDATE_LIST_WITH_BOUNDARY_CHANGE — Update the threat list in the same change that adds or moves a trust boundary or data flow.
The standards treat threat modeling as continuous, not a one-time design task. If you leave the list behind, it describes a system that no longer exists. The cost is editing one more file in such changes.

KEEP_MODEL_BESIDE_CODE — Keep the threat model as a short markdown file beside the design or code, unless the team already uses a modeling tool.
A file in the repo is reviewed with the change that affects it. Tools such as Threat Dragon 2.6.2 or pytm 1.4.0 help larger systems. Threagile has had no release since July 2024. This is a practitioner default, not a measured result.

TREAT_MODEL_FLAGS_AS_CLAIMS — Treat each control flag in a model-as-code file as a claim that needs a test.
pytm 1.4.0 raises a threat only when a control is marked absent. If you mark every control present on three seeded models, it finds none of the 36 flaws. Marking absent only known missing controls found 22, and defaults found 24, with 200 to 242 findings per model. No variant found a race or a skipped step.

CHECK_GENERATED_THREATS — Check every generated threat against the diagram's boundaries, and treat the list as candidates.
Trained people missed most threats with STRIDE. A 2025 preprint found language models classified 5G threats into STRIDE categories with at most 72% accuracy. A registered study expected people who trust the first answer to accept more false threats. The cost is reviewing each item.

STATE_THREAT_SCOPE_IN_TICKETS — State the threat and its scope in the ticket for a coding agent, such as "many processes at once" instead of "several times".
In a trial of 12 agent tasks, 3 of 3 agents used an atomic update when the ticket said many workers call at once. If the ticket says only that Stripe may call several times, agents can miss it: 3 of 3 kept event ids in memory. The cost is a longer ticket.

LIST_RACE_ON_EVERY_LIMIT — List a limit-overrun race for every check-then-act rule, such as single-use coupons, balances, quotas, and invites.
A conditional UPDATE, a row lock, or a unique insert gave exactly 1 redeem every time. If you only check then act, 30 simultaneous redeems of one coupon succeed a median 27 times, in 50 of 50 PostgreSQL 18.6 trials. A balance read-then-write succeeded a median 25 times. PortSwigger's single-packet attack sends 20 to 30 requests with a 1 ms median spread.

LIST_STATE_SKIP_PER_WORKFLOW — List the threat of calling any later step of a workflow directly, such as shipping an order that was never paid.
OWASP API6:2023 names unrestricted access to sensitive business flows, and STRIDE has no prompt for a skipped step. If you trust the path the client took, a caller can run a later step directly. Check the state stored on the server at each step, and test by calling the last step first. The cost is one state check per step.

TEST_TENANT_RULE_PER_ENDPOINT — Test the tenant rule of every endpoint that takes an object id with a second tenant's user.
Broken access control is first in OWASP 2025, found in 100% of tested applications, and API1:2023 names object-level authorization. In the agent trial, 3 of 3 added the tenant filter when the table showed a tenant column. Look where it is hidden: caches, search indexes, exports, and background jobs.

LIST_WRITABLE_FIELDS — List the fields each write endpoint may set, and refuse role, tenant, and price fields from the request body.
OWASP API3:2023 covers property-level authorization; test with a PATCH that carries an extra field. If a handler applies the body as one update, a member can send role=admin. The cost is a schema per endpoint.

TREAT_STAFF_TOOLS_AS_ACTORS — Treat support and admin tools as actors with their own threats, such as impersonation without a reason, a customer-visible record, or an audit entry.
Staff tools sit behind single sign-on, so reviews often skip them. This is practitioner consensus with no published measurement. The cost is an audit table and a consent step.

INCLUDE_TENANT_IN_CACHE_KEYS — Include the tenant and the user in every cache key and every search filter.
This is practitioner consensus with no published measurement, and all three analyst runs from short notes flagged it. If you use a key such as GET:path?query, it serves one tenant's answer to the next caller. The cost is lower cache hit rates across tenants.

LIST_SSRF_TO_METADATA — List server-side request forgery to internal addresses and the cloud metadata endpoint for every feature that fetches a user-supplied URL.
Previews, imports, and image fetchers turn the server into the attacker's client. OWASP 2025 folds this into broken access control. AWS IMDSv1 answers a plain GET. IMDSv2 needs a PUT token, rejects a PUT with X-Forwarded-For, and starts with a hop limit of 1.

PIN_VALIDATED_IP_FOR_FETCH — Pin the connection to the IP address you validated, and check every redirect again before following it.
A pinned IP with checked redirects let 0 of 12 bypass forms reach an internal service, on Python 3.11 to 3.14. If you use no check, 11 get through, and a text blocklist lets 5 through. Resolve-and-check with a second lookup and unchecked redirects let 3. Checked redirects let 1, a DNS rebinding.

MODEL_WEBHOOKS_AS_REPLAYABLE — Model every incoming webhook as forgeable, replayable, and duplicated until its signature, timestamp window, and event id are checked.
Stripe retries undelivered events for up to three days and sometimes sends one twice. If you rely on the SDK alone, duplicates get through. By default stripe-python 16.0.0 rejects timestamps older than 300 seconds, yet a twice-sent signed event ran the handler twice. The cost is storing processed event ids.

VERIFY_WEBHOOK_RAW_BODY — Verify the webhook signature over the raw request bytes before parsing the body.
Stripe signs the exact bytes. If you parse first, re-dumped JSON can fail the check, and teams are tempted to skip it. In stripe-python 16.0.0 it failed in 2 of 3 forms, passing only when whitespace and escapes happened to match. The cost is access to the raw body.

STORE_EVENT_IDS_DURABLY — Store processed event ids in the database under a unique key, not in process memory.
A unique key in the database is shared by every process. If you keep ids in memory, a second process fulfils the same event again, 3 of 3 times. In the agent trial, 3 of 3 webhook handlers kept ids in a set. The cost is a table and a transaction.

TEST_HANDLERS_WITH_INSTALLED_SDK — Test each generated security handler against the installed library version with a valid, forged, stale, and duplicate event.
Model knowledge lags releases. If you trust generated code, it can break: in the agent trial, 3 of 3 handlers called .get on the Stripe event. That worked on stripe-python 11.6.0 and raised AttributeError on 16.0.0, where events are no longer dicts. The cost is one test file per handler.

INCLUDE_CI_AS_TRUST_BOUNDARY — Include the CI pipeline and its secrets in the diagram as a trust boundary that pull requests cross.
The 2025 Nx compromise stole a publish token through a `pull_request_target` workflow added five days earlier. If your diagram stops at the running service, it misses the path to production. The cost is one more boundary to walk.

MODEL_VENDORS_AS_BREACHABLE — Model each vendor SDK and API as a party that can be breached or can leak, and write down what data it receives.
The 2026 DBIR counts third parties in 48% of breaches, against 30% a year earlier. A vendor holding a copy of customer data adds a store you do not control. The cost is a vendor inventory.

LIST_FAIL_OPEN_PATHS — List what happens when each check itself errors or times out, and require that the answer is deny.
OWASP added Mishandling of Exceptional Conditions as A10:2025, covering fail-open errors. Test by making the dependency fail. The cost is a failure test per check.

MODEL_LLM_TOOLS_AS_DEPUTIES — Model each tool an LLM feature can call as usable by anyone who can put text in front of the model, including retrieved documents.
OWASP's 2025 LLM Top 10 ranks prompt injection first and excessive agency sixth. Indirect injection arrives through content the user never typed, so the tool runs with the app's permissions on the attacker's instructions. Require confirmation for writes. The cost is narrower tools.

RUN_TOOLS_AS_CALLER — Run tools and retrieval with the caller's identity, so the data layer enforces permissions and the prompt does not.
Filter the vector search by tenant before the query runs; this follows from the OWASP excessive agency entry, with no published measurement. If you use a service account and write the user id into the prompt, a persuaded model can read any tenant.

ALLOW_OWN_IMAGE_HOSTS — Allow only image hosts you own when rendering model output, and set the CSP img-src to match.
In Chromium 156, a CSP img-src of self, or a host allowlist, gave 0 requests. If you rely on sanitizing, a markdown image with data in its URL still sends a request. This happened with markdown-it 14.1.0 (html off) and DOMPurify 3.2.6 defaults. html on allowed an onerror script, which DOMPurify stopped.

CAP_AGENT_LOOP_COST — Cap the steps, tokens, and spend of each agent turn and of each user.
OWASP lists unbounded consumption as LLM10:2025, though no published measurement of cap values exists. If you set no cap, a prompt that induces endless tool calls exhausts the budget before any alert fires. The cost is a refused long task.

PIN_TOOL_SERVER_VERSIONS — Pin the exact version and hash of every tool server an agent starts.
pytm 1.4.0 added an agent threat for untrusted tool launch settings. If you run a command such as npx with an unpinned package, it fetches whatever is newest at each start. The cost is a manual update step.

USE_VERIFIED_LINKS_FOR_RETURNS — Use a verified https app link for OAuth returns, and require PKCE for any custom scheme.
RFC 8252 says public native clients MUST use PKCE, and Android cannot verify a custom scheme through assetlinks.json. If you use a private-use scheme, several apps can register it, so another app can receive the code. The cost is hosting a domain file.

CONFIRM_LINK_STARTED_ACTIONS — Confirm with the user before any payment or data change that a deep link starts, and validate every link parameter.
This is practitioner consensus with no published measurement. If you act on a link without asking, any web page or app can start the action with a link such as myapp://pay?to=...&amt=.... The cost is one extra tap.

SCOPE_WEBVIEW_BRIDGE — Scope a WebView JavaScript bridge to pages you own, and expose no method that returns a token.
This is practitioner consensus with no published measurement, and OWASP MASVS has a platform-interaction group for it. If you expose a bridge broadly, every page the WebView loads can use it, including pages reached through links. The cost is moving token work to native code.

LIST_SDK_DATA_FLOWS — List what each analytics and session replay SDK receives, and mask password and card fields in recordings.
LINDDUN calls it linkability when data links one person across apps; this is practitioner consensus with no published measurement. If you send an advertising id with a hashed email, you create that link. The cost is fewer analytics fields.

SET_RETENTION_FOR_PERSONAL_DATA — Set a retention limit and a deletion path for every store of personal data.
LINDDUN lists lacking data lifecycle management under non-compliance. If you keep chat logs with names and account numbers forever, they are a leak waiting for a breach. The cost is a deletion job.

# Output Shape

WRITE_THREAT_TABLE — Write the threat list as a table with threat, boundary, STRIDE letter, response, rank, and test, as below.
One row per threat keeps each decision visible and reviewable. The cost is a file to update with the design.

```markdown
| Threat | Boundary | STRIDE | Response | Rank | Test |
|---|---|---|---|---|---|
| Other tenant reads an invoice by id | API ↔ client | I | mitigate: owner check | high | test_other_tenant_cannot_read_invoice |
| Webhook replayed | provider ↔ API | T | mitigate: signed timestamp and stored event id | medium | test_webhook_rejects_old_and_duplicate_event |
| Coupon redeemed twice at once | API ↔ database | none fits | mitigate: conditional update | high | test_30_parallel_redeems_succeed_once |
```

# Validation

DRAW_FLOW_BEFORE_THREATS_CHECK — Confirm the threat list has a data flow with trust boundaries marked.
WALK_STRIDE_PER_CROSSING_CHECK — Verify every flow crossing a boundary has at least one STRIDE prompt considered.
ASSUME_WEAK_CHECK_IF_UNSTATED_CHECK — Confirm every threat written for an undescribed check carries the word assumed and a question for the author.
ANSWER_EACH_THREAT_ONCE_CHECK — Confirm every threat has one response, and accepted or transferred risk names an owner.
NAME_TEST_PER_MITIGATION_CHECK — Confirm every mitigated threat names an existing test or a tracked issue to write one.
LIST_RACE_ON_EVERY_LIMIT_CHECK — Confirm every check-then-act limit in the change has a race threat and an atomic answer.
LIST_STATE_SKIP_PER_WORKFLOW_CHECK — Verify every multi-step workflow has a test that calls the last step first.
TEST_TENANT_RULE_PER_ENDPOINT_CHECK — Verify every endpoint that takes an object id has a test where a second tenant's user gets a refusal and no data.
LIST_WRITABLE_FIELDS_CHECK — Confirm every write endpoint names its settable fields and has a test that sends role and tenant fields.
PIN_VALIDATED_IP_FOR_FETCH_CHECK — Verify every URL fetcher connects to the checked address and has a test with decimal, redirect, and rebinding addresses.
VERIFY_WEBHOOK_RAW_BODY_CHECK — Verify every webhook handler has tests for a forged, stale, and duplicate event, run against the installed library.
MODEL_LLM_TOOLS_AS_DEPUTIES_CHECK — Confirm each LLM-callable tool lists who can influence its input and what it can write.
ALLOW_OWN_IMAGE_HOSTS_CHECK — Confirm the chat page sets a CSP img-src and renders no image from a host outside the allowlist.
USE_VERIFIED_LINKS_FOR_RETURNS_CHECK — Confirm every OAuth redirect uses a verified https link or sends a PKCE challenge.
RUN_BASICS_SCRIPT_CHECK — Run `python3 -I references/check_basics.py <changed paths>`, and fix each rule it reports or write the reason beside `basics-ok`.
