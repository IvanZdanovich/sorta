# STRIDE session order, ranking, and model storage

INTERNET_REACHABLE_FLOWS_BEFORE_INTERNAL — Insider paths come second.
Wrong: start with an internal tool. The session ends before you reach the public endpoint.
Check: the first flows in the list are public.
Why: the 2026 Verizon DBIR (incidents to 31 October 2025) shows exploited vulnerabilities as the top entry route at 31% of breaches, with stolen credentials at 13%. Third-party involvement rose from 30% to 48%.

STRIDE_BASE_LINDDUN_ONLY_FOR_PERSONAL_DATA — LINDDUN is a privacy pass that you add to STRIDE.
Wrong: use LINDDUN or attack trees alone. Each missed flaws that STRIDE found.
Check: a change with personal data has both passes.
Why: on three seeded systems with 12 known flaws each, STRIDE reported 36 of 36, attack trees 33, and LINDDUN 27. One run each, so treat the gap as a default.

RANK_HIGH_MEDIUM_LOW_WITH_FIX_COST_BESIDE — Use impact and likelihood; a cheap fix to a medium threat can go first.
Wrong: multiply factor scores. Raters disagree, and the product ignores the effort to fix.
Check: each threat has both values.
Why: Microsoft dropped DREAD scores for this reason.

ACCEPTED_OR_TRANSFERRED_RISK_HAS_LOG_OR_ALERT — Someone must read the alert.
Wrong: accept a risk with no signal. Nobody will see it being used.
Check: each such threat names its signal.
Why: OWASP lists logging and alerting failures as A09 in 2025.

MODEL_AS_MARKDOWN_BESIDE_CODE — This is a practitioner default, unless the team already uses a modeling tool.
Wrong: keep it in a separate wiki. Nobody updates it with the code.
Check: the file is reviewed with the change.
Why: Threat Dragon 2.6.2 or pytm 1.4.0 help larger systems. Threagile has had no release since July 2024.

PYTM_CONTROL_FLAG_IS_CLAIM_NEEDING_TEST — pytm raises a threat only when a control is marked absent.
Wrong: mark every control present. pytm 1.4.0 then found none of 36 seeded flaws.
Check: each present flag names a test.
Why: its defaults found 24, with 200 to 242 findings per model, and no variant found a race.

GENERATED_THREATS_ARE_CANDIDATES_CHECKED_AGAINST_DIAGRAM — Review each item against the boundaries.
Wrong: accept the first list. It holds false threats, and misses real ones.
Check: each kept threat names a boundary in the diagram.
Why: a 2025 preprint found language models classified 5G threats into STRIDE categories with at most 72% accuracy.

AGENT_TICKET_STATES_THREAT_AND_SCOPE — Write "many processes at once", not "several times".
Wrong: the ticket says only that Stripe may call several times. Agents can miss it.
Check: the ticket names who acts and at what scale.
Why: 3 of 3 agents used an atomic update when the ticket said many workers call at once. When it said Stripe may call several times, 3 of 3 kept event ids in memory.
