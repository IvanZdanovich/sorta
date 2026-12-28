---
name: guidance-topic-research
description: Use when researching a topic in depth before a skill, agent, or rule is written about it - writing the study prompt, running the study into notes, and reporting tagged findings. Not for writing the unit itself; use claude-skill-writing, claude-rule-writing, or claude-subagent-writing.
---

# Intent

Produce a report of tagged findings, from a study the user approved, that an authoring skill can turn into a skill, agent, or rule.
When entries conflict or none applies, choose the reading that keeps a claim tied to its source, and measured evidence over asserted.

# Steps

FLOW: SCREEN → PLAN → STUDY → REPORT → VALIDATE ↺ STUDY → HAND

SCREEN — Screen the request against `STUDY_ONLY_TOPIC_NO_UNIT_OR_REPORT_COVERS` and the units already installed.
Done when the topic, the unit kind it will likely become, its target, and any earlier report to extend are named. The target is what the unit must help its reader do, and in which kind of project.

PLAN — Plan the study in a prompt written from `references/study-prompt-template.md`, approved as `WRITTEN_PROMPT_APPROVED_BY_USER_BEFORE_STUDY` requires.
Done when the user approved the prompt and struck the topics they do not need. It pins versions, names the earlier work to reuse, lists the evidence tags, and numbers the topics with a decision after each. It names the Item format, the deliverables, and the notes and report paths.

STUDY — Study each numbered topic, writing findings, scripts, fixtures, and raw output into the notes folder.
Done when every topic has tagged findings in the notes file, and every failure passed `FAILURE_TRACED_PAST_TRIGGER_TO_CHANGEABLE_CAUSE` and `CAUSE_KEPT_ONLY_IF_ITS_CONTEXT_MATCHES_UNIT_TARGET`. Every measurement has its script, raw output and saved table, and every run passed `TOOL_RUN_SHOWS_NON_ZERO_FILE_OR_CASE_COUNT`. Return here from REPORT when a deliverable needs a number the notes lack.

REPORT — Report the study in the order and format the prompt asks for.
Done when every deliverable is present, the number-check script lists no miss, and the unmeasured list exists.

VALIDATE — Validate the study by running every check in `# Validation`, fixing each failure.
Done when every check passes. Return to STUDY when a fix needs a number or a source the notes lack.

HAND — Hand the finished work to the authoring skill for that kind of guidance, and stop there.
Done when the user has the report path, the likely unit kind, the unmeasured list, and the check scripts the fixture proved. If you write the unit from here, two skills decide what an entry is, and their advice drifts apart.

# References

| Situation                                               | File                                                              |
| ------------------------------------------------------- | ----------------------------------------------------------------- |
| Writing the study prompt                                | `references/study-prompt-template.md`                             |
| Running a tool, a benchmark, or a fixture for the study | `references/study-benchmark-runs-seeded-cases-and-tool-checks.md` |
| Writing the notes folder, or finishing the report       | `references/study-notes-folder-and-final-report-checks.md`        |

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
Why: one batch planned 10 to 18 topics and pinned up to 25 tools per study.

WRITTEN_PROMPT_APPROVED_BY_USER_BEFORE_STUDY — Let the user strike topics whose decision they do not need.
Wrong: find a wrong scope after the report. You must run the study again.
Check: the user approved the prompt before the first study search or run.

EVERY_PROMPT_TOPIC_ENDS_WITH_THE_UNITS_DECISION — The arrow line is what the user reads to strike topics.
Wrong: add a topic with no decision behind it. You research it in full, and the conversion drops it as background.
Check: every topic in the prompt ends with a decision line.

EARLIER_PINS_FIXTURE_AGENT_MISTAKES_REUSED — Measure a number again only when its tool version changed or the unit's advice depends on it.
Wrong: measure everything from the start. The same numbers come back after hours of work.
Check: the prompt names the earlier report it reuses, or states that none exists.

TOOL_RELEASE_AND_DATE_PINNED_BEFORE_ADVICE — The model's training data is older than the release record.
Wrong: give advice from memory. It can be wrong.
Check: the report names a version and release date for every tool it advises on.
Why: in one study, a linter's default rule set grew from 59 to 413 rules after the training cutoff.

FINDING_TAGGED_BY_HOW_IT_WAS_OBTAINED — Use measured, vendor-run, run for this study, documented, asserted, or inferred.
Wrong: trust vendor numbers or blog rankings. They often disagree with independent data.
Check: every finding in the notes and the report carries one evidence tag.
Why: blogs ranked one young type checker last, yet the official conformance suite passed it on 133 of 146 tests, ahead of the most used checker.

FAILURE_TRACED_PAST_TRIGGER_TO_CHANGEABLE_CAUSE — Go behind the condition that triggers it, and stop at a cause the unit can change.
Wrong: stop at the trigger. The unit bans one form, and the same failure returns in another.
Check: every failure in the report names its trigger and the cause behind it, each with its own evidence tag.
Why: one trigger was a database query inside a loop, and the likely cause was that agents never see the query count. That led to a test that counts queries.

CAUSE_KEPT_ONLY_IF_ITS_CONTEXT_MATCHES_UNIT_TARGET — The context is the tool version, the AI model, the project size, and who did the work.
Wrong: keep a cause from another context. The unit guards against a failure its readers never meet.
Check: every kept cause names its context and why it fits the unit's target, and every dropped cause is listed with a reason.
Why: one study found that newer models already avoid a load-testing mistake that older advice blamed on agents.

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
