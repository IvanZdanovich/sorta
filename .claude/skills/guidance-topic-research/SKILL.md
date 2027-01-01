---
name: guidance-topic-research
description: Use when researching a topic in depth before a skill, agent, or rule is written about it - writing the study prompt, running the study into notes, and reporting tagged findings. Not for writing the unit itself; use claude-skill-writing, claude-rule-writing, or claude-subagent-writing.
---

# Intent

Produce a report of tagged findings, from a study the user approved, that an authoring skill can turn into a skill, agent, or rule.
When entries conflict or none applies, choose the reading that keeps a claim tied to its source, and measured evidence over asserted.
A paid source is never evidence.

# Steps

FLOW: SCREEN → SWEEP → PLAN → STUDY → REPORT → VALIDATE ↺ STUDY → HAND

SCREEN — Screen the request against `STUDY_ONLY_TOPIC_NO_UNIT_OR_REPORT_COVERS` and the units already installed.
Done when the topic, the unit kind it will likely become, its target, and any earlier report to extend are named. The target is what the unit must help its reader do, and in which kind of project.

SWEEP — Sweep the topic for blind spots with `references/topic-blind-spot-passes-and-coverage-limits.md`.
Done when every pass has a line in the notes: what it added and what was kept, or why it was skipped. If you sweep after the user approves the prompt, each new topic needs a second approval.

PLAN — Plan the study in a prompt written from `references/study-prompt-template.md`, approved as `WRITTEN_PROMPT_APPROVED_BY_USER_BEFORE_STUDY` requires.
Done when you struck each topic that changes no decision, and the user approved the prompt. It pins versions, names the earlier work to reuse, lists the evidence tags, and numbers the topics with a decision after each. It names the Item format, the deliverables, and the notes and report paths.

STUDY — Study each numbered topic, writing findings, scripts, fixtures, and raw output into the notes folder.
Done when every topic has tagged findings in the notes file, and every finding has a verdict from `references/testing-a-point-by-the-reason-it-should-work.md`. Every topic also passed `references/deduction-rival-causes-and-shallow-point-checks.md`. Every measurement has its script, raw output and saved table, and every run passed `TOOL_RUN_SHOWS_NON_ZERO_FILE_OR_CASE_COUNT`. Return here from REPORT when a deliverable needs a number the notes lack.

REPORT — Report the study in the order and format the prompt asks for.
Done when every deliverable is present, the number-check script lists no miss, and the unmeasured list and the blind spot section exist.

VALIDATE — Validate the study by running every check in `# Validation`, fixing each failure.
Done when every check passes. Return to STUDY when a fix needs a number or a source the notes lack.

HAND — Hand the finished work to the authoring skill for that kind of guidance, and stop there.
Done when the user has the report path, the likely unit kind, the unmeasured list, and the check scripts the fixture proved. If you write the unit from here, two skills decide what an entry is, and their advice drifts apart.

# References

Writing the study prompt: `references/study-prompt-template.md`
Looking for what the topic list misses: `references/topic-blind-spot-passes-and-coverage-limits.md`
Testing a finding by its reason, or tracing a failure: `references/testing-a-point-by-the-reason-it-should-work.md`
Checking a conclusion, or finding thin and lost points: `references/deduction-rival-causes-and-shallow-point-checks.md`
Running a tool, a benchmark, or a fixture for the study: `references/study-benchmark-runs-seeded-cases-and-tool-checks.md`
Writing the notes folder, or finishing the report: `references/study-notes-folder-and-final-report-checks.md`

# Reasoning Principles

STUDY_ONLY_TOPIC_NO_UNIT_OR_REPORT_COVERS — Extend an earlier report instead, to reuse its fixture, version pins, and sources.
Wrong: start a new study beside an old report. You pay again for the hours of searching and measuring.
Check: the installed units and earlier reports were searched.

FRESH_AGENT_PROBED_PER_PLANNED_UNIT_BEFORE_STUDY — Give it one short task and no guidance, and strike every topic it already gets right.
Wrong: skip it. You may research topics in full for nothing.
Check: the prompt strikes every topic the baseline probe exercised and got right, striking no unexercised topic the user kept.
Why: in one batch of three studies, a later trial showed two of four planned units changed no scored result.

MAX_8_TOPICS_PIN_ONLY_TOOLS_THE_UNIT_NAMES — Each topic costs its own search, and often a fixture.
Wrong: add topics that compare the chosen stack with alternatives. They decide nothing the units keep, as happened there.
Check: the prompt holds at most eight topics and pins only tools the unit names.

WRITTEN_PROMPT_APPROVED_BY_USER_BEFORE_STUDY — Choose the topics yourself, and show the struck ones with a reason, so that a "yes" is enough.
Wrong: hand over twelve topics to choose from. The user knows the topic less than your sweep does, and keeps them all.
Check: the user approved the prompt before the first study search or run, and the prompt asks no other question.

EVERY_PROMPT_TOPIC_ENDS_WITH_THE_UNITS_DECISION — The arrow line shows why the topic was kept.
Wrong: add a topic with no decision behind it. You research it in full, and the conversion drops it as background.
Check: every topic in the prompt ends with a decision line.

EARLIER_PINS_FIXTURE_AGENT_MISTAKES_REUSED — Measure a number again only when its tool version changed or the unit's advice depends on it.
Wrong: measure everything from the start. The same numbers come back after hours of work.
Check: the prompt names the earlier report it reuses, or states that none exists.

TOOL_RELEASE_AND_DATE_PINNED_BEFORE_ADVICE — The model's training data is older than the release record.
Wrong: give advice from memory.
Check: the report names a version and release date for every tool it advises on.
Why: in one study, a linter's default rule set grew from 59 to 413 rules after the training cutoff.

FINDING_TAGGED_BY_HOW_IT_WAS_OBTAINED — Use measured, seller-run, run for this study, documented, asserted, or inferred.
Wrong: trust blog rankings. They often disagree with independent data.
Check: every finding in the notes and the report carries one evidence tag.

PAID_OR_SELLER_SOURCE_NEVER_SUPPORTS_A_FINDING — Payment is often indirect: an owner, a job, a commission, a free product, or a study that a company ordered.
Wrong: keep a seller's number because it carries a tag. In one study, numbers from seven sellers reached the drafted skills that way.
Check: each finding still stands after every source that gains from it is removed. If not, run the test yourself, or mark the finding "unproven".
Why: a seller's documentation still counts for how its own product works.

WHO_GAINS_WRITTEN_BESIDE_EACH_SOURCE — Look up the author's employer, the publication's owner, and who ordered the study.
Wrong: search the page only for "sponsored". Hidden payment carries no label.
Check: each source in the notes names who gains from the claim, or says "none found" with what was looked up.

OBSERVATION_IN_NOTES_FILE_WHEN_FOUND — A long study outlives its context window.
Wrong: rely on the conversation. You lose the exact numbers and messages that only the notes file keeps.
Check: each number and error text is in the notes file.

# Output Shape

PROMPT_AT_PROMPTS_TOPIC_SLUG_MD — Use lowercase kebab-case, as in `prompts/<topic-slug>.md`, and keep it wherever the notes and report are.
Wrong: leave the prompt in the chat. Nobody can run the study again after an upgrade.
Check: the prompt file is in that folder.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
SCREEN_CHECK — Confirm no installed unit or earlier report covers the topic, or that the study extends it.
