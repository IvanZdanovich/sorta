---
name: guidance-topic-research
description: Use when researching a topic in depth before a skill, agent, or rule is written about it - writing the study prompt, running the study into notes, and reporting tagged findings. Not for writing the unit itself; use claude-skill-writing, claude-rule-writing, or claude-subagent-writing.
---

# Intent

Produce a report of tagged findings, from a study the user approved, that an authoring skill can turn into a skill, agent, or rule.
When entries conflict or none applies, choose the reading that keeps a claim tied to its source, and measured evidence over asserted.

# Steps

FLOW: SCREEN → PLAN → STUDY → REPORT → VALIDATE ↺ STUDY → HAND

SCREEN — Screen the request against `STUDY_ONLY_UNCOVERED_GROUND` and the units already installed.
Done when the topic, the unit kind it will likely become, its target, and any earlier report to extend are named. The target is what the unit must help its reader do, and in which kind of project.

PLAN — Plan the study in a prompt written from `references/study-prompt-template.md`, approved as `GET_PROMPT_APPROVED_FIRST` requires.
Done when the user approved the prompt and struck the topics they do not need. It pins versions, names the earlier work to reuse, lists the evidence tags, and numbers the topics with a decision after each. It names the Item format, the deliverables, and the notes and report paths.

STUDY — Study each numbered topic, writing findings, scripts, fixtures, and raw output into the notes folder.
Done when every topic has tagged findings in the notes file, and every failure passed `TRACE_CAUSES_BEHIND_FAILURES` and `JUDGE_CAUSES_IN_CONTEXT`. Every measurement has its script, raw output and saved table, and every run passed `CHECK_TOOL_SAW_INPUT`. Return here from REPORT when a deliverable needs a number the notes lack.

REPORT — Report the study in the order and format the prompt asks for.
Done when every deliverable is present, the number-check script lists no miss, and the unmeasured list exists.

VALIDATE — Validate the study by running every check in `# Validation`, fixing each failure.
Done when every check passes. Return to STUDY when a fix needs a number or a source the notes lack.

HAND — Hand the finished work to the authoring skill for that kind of guidance, and stop there.
Done when the user has the report path, the likely unit kind, the unmeasured list, and the check scripts the fixture proved. If you write the unit from here, two skills decide what an entry is, and their advice drifts apart.

# Reasoning Principles

STUDY_ONLY_UNCOVERED_GROUND — Study a topic only when no installed unit or earlier report already covers it.
A study costs hours of searching and measuring. Extending an earlier report reuses its fixture, its version pins, and its sources. The cost is reading the old report before planning the new study.

PROBE_BASELINE_BEFORE_STUDY — Probe a fresh agent with no guidance on one short task per planned unit, and strike every topic it already gets right.
A probe of a few minutes finds useless units before the study starts. If you skip it, you may research topics in full for nothing. In one batch of three studies, a later trial showed two of four planned units changed no scored result. The cost is one short session per unit before the prompt.

CAP_STUDY_SCOPE — Cap a study at eight topics, and pin only the tools the unit will name.
Each topic costs its own search, and often a fixture. The same batch planned 10 to 18 topics and pinned up to 25 tools per study. If you add topics that compare the chosen stack with alternatives, they decide nothing the units keep, as happened there. The cost is a second study when a struck question turns out to matter.

GET_PROMPT_APPROVED_FIRST — Get the user's approval of the written prompt before the study starts, and let them strike topics whose decision they do not need.
The prompt fixes the topics, the deliverables, and the paths for hours of work, and each struck topic saves its own search and measurement. If you find a wrong scope after the report, you must run the study again. The cost is one wait for the user's reply.

END_TOPICS_WITH_DECISION — End every numbered topic in the prompt with the one decision the unit will make from it.
The arrow line is what the user reads to strike topics. If you add a topic with no decision behind it, you research it in full, and the conversion drops it as background. The cost is thinking through the unit's decisions before the prompt.

COPY_EARLIER_WORK — Copy the pins, fixture and agent-mistakes findings of an earlier nearby report, and re-check only what changed.
Pins, fixtures and agent mistakes repeat across studies. Re-measuring a number is justified only when its tool version changed or the unit's advice depends on it. The cost is trusting an old number until its version moves.

PIN_VERSIONS_BEFORE_ADVICE — Pin the current release and its date for every tool studied before writing any advice.
The model's training data is older than the release record. If you give advice from memory, it can be wrong. In one study, a linter's default rule set grew from 59 to 413 rules after the training cutoff. The cost is one lookup per tool.

TAG_EVERY_FINDING — Tag every finding with how it was obtained: measured, vendor-run, run for this study, documented, asserted, or inferred.
The tag decides how firmly the unit may state the advice. If you trust vendor numbers or blog rankings, they often disagree with independent data. Blogs ranked one young type checker last, yet the official conformance suite passed it on 133 of 146 tests, ahead of the most used checker. The cost is a tag on every finding in the notes.

TRACE_CAUSES_BEHIND_FAILURES — Trace each failure past the condition that triggers it to the reason behind that condition, and stop at a cause the unit can change.
In one study, the trigger was a database query inside a loop, and the likely reason was that agents never see the query count. That reason pointed to a test that counts queries, not to one more banned pattern. If you stop at the trigger, the unit bans one form, and the same failure returns in another. The cost is a few more searches per failure.

JUDGE_CAUSES_IN_CONTEXT — Judge each cause in the context where it was seen, and keep it only when that context matches the target of the planned unit.
The context is the tool version, the AI model, the project size, and who did the work. One study found that newer models already avoid a load-testing mistake that older advice blamed on agents. If you keep a cause from another context, the unit guards against a failure its readers never meet. The cost is a list of dropped causes, each with its reason, so a later study can check them again.

MEASURE_CLAIMS_UNIT_NEEDS — Measure a claim yourself when the unit's advice depends on it and no independent measurement exists.
Seed known cases into a small fixture, run every option on it, and score the output with a script. If you trust documentation alone, it can be wrong. It said a rule covered a blocking call, but the fixture showed it missed the chained form. The cost is a fixture and a scoring script for each study.

BENCHMARK_ONE_PAIR — Benchmark at most one pair of options per study, and decide the other choices from documentation and published data.
Each benchmarked option needs its own setup, a warm-up and three runs. If you take a timing that decides no entry, the conversion drops it as background. The cost is weaker evidence for the secondary choices.

MARK_SEEDED_CASES — Mark each seeded case with a comment id on its line, such as `# D07`, that the scoring script reads.
With markers, a script maps each reported line to a case and counts the rest as noise. If you score by hand, results change between runs and cannot be repeated after a tool upgrade. The cost is keeping each marker on the exact line.

CHECK_TOOL_SAW_INPUT — Check that every tool run reports a non-zero count of files or cases before trusting its result.
A scanner that skipped ignored folders printed "Scanning 0 files" and exited 0. If you read that as clean, it looks like a tool with no false alarms. The cost is one count check per run.

RUN_BY_CLAIM — Run detection counts once, and time only the options that decide a choice, as the median of three after one warm-up.
A detection count does not change between runs, so four runs add time and no information. If you time only once, cache warm-up mixes into the number: a type checker's first run took 25 seconds, later runs under one. Tag a one-run result `[RR-1run]`. The cost is weaker timing evidence for options that do not decide the choice.

RECORD_MACHINE_AND_VERSIONS — Record the hardware, the operating system, and every tool version next to each measurement.
A number can be compared or repeated only with its machine and versions. If you record the number alone, the next upgrade makes it look wrong for no visible reason. The cost is one environment block in the notes.

TEST_LARGE_CODEBASE_IF_CLOSE — Test on one large real open-source codebase only when two finalists stay within noise on the fixture and the choice depends on scale.
A small fixture can hide costs that appear at scale. On a 200,000-line service, one type checker reported 503 errors where the current checker reported none. A clear fixture result needs no clone. The cost is missing a scale effect when the fixture result looked clear.

KEEP_RAW_OUTPUT — Keep the last raw output, script and fixture of each measurement in the notes folder, and a cloned codebase as its commit hash.
A clone can be fetched again from the hash. If no file supports a number in the report, it cannot be checked or rerun. The cost is a second download to rerun on a large codebase.

KEEP_INSTALLS_OUT_OF_NOTES — Keep installed dependencies, build output and clones out of the notes folder, and record the lockfile and commit hash instead.
The push never deletes files, so pushed files stay in the research branch's history. If you leave installs in the notes folder, they get pushed: one push carried about 12,800 `node_modules` files. The cost is a reinstall to rerun a measurement.

WRITE_TABLES_AS_DATA — Write each result table to a CSV or JSON file in the notes folder, and quote report numbers from those files.
A number read from a file does not change on the way into the report, and a script can compare the two. The cost is one small file per table.

WRITE_NOTES_DURING_STUDY — Write each observation, number, and error text to the notes file when you find it.
A long study outlives its context window, and the conversation gets summarized. If you rely on the conversation, you lose the exact numbers and messages that only the notes file keeps. The cost is a pause after each finding.

NAME_WHAT_STAYS_UNMEASURED — Name in the report every question the study did not measure.
A named gap warns the unit's writer not to give firm advice there. If you leave a gap unnamed, it reads as covered, and the unit turns it into confident advice. The cost is time to list the gaps.

RECHECK_REPORT_NUMBERS — Recheck every number in the report against the saved tables with a script that lists each number it cannot find, before handing it over.
A script compares all numbers in seconds, and only the listed misses need reading. If you copy numbers by hand without a check, they change on the way: in one report, two counts differed from their raw output. The cost is one short script per study.

ASK_FOR_ITEMS_ONCE — Ask the study for its findings once, as up to 30 Items, with a short form for Items that decide nothing.
A ceiling lets a thin topic stop early, and a padded Item only gives the unit's writer more to cut. If you also ask for principles and recommendations, they restate the Items, and the conversion reads only the Items. The cost is a report that is less standalone for a human reader.

# Output Shape

WRITE_PROMPT_TO_PROMPTS — Write the study prompt to `prompts/<topic-slug>.md`, with the slug in lowercase kebab-case.
The prompt is kept wherever the notes and the report are kept, so the study can be rerun after an upgrade from one place. The cost is that the prompt leaves the code when the notes do.

TITLE_STUDY_EFFECTIVE_TOPIC — Title the study "Effective <Topic>" and use that one title for the notes folder and the report.
The notes go to `research_notes/Effective <Topic>/` and the report to `reports/Effective <Topic>.md`. One title lets anyone find the notes behind a report. The cost is paths with spaces.

OPEN_NOTES_WITH_INDEX — Open the notes file with a list of the folder's files, the environment, and every tool version.
A reader rechecking a number starts from that list, and a later study reuses the environment block. The cost is keeping the list current.

END_REPORT_WITH_ITEMS — End the report with its Items and deliverables, after the evidence they rest on.
The unit is written from the Items, and the deliverables become its checks. At the end, they can cite every section above them. The cost is a long report to read before the useful part.

# Validation

SCREEN_CHECK — Confirm no installed unit or earlier report covers the topic, or that the study extends it.
PROBE_BASELINE_BEFORE_STUDY_CHECK — Confirm the prompt strikes every topic the baseline probe exercised and got right, striking no unexercised topic the user kept.
CAP_STUDY_SCOPE_CHECK — Verify the prompt holds at most eight topics and pins only tools the unit names.
GET_PROMPT_APPROVED_FIRST_CHECK — Confirm the user approved the prompt before the first study search or run.
END_TOPICS_WITH_DECISION_CHECK — Verify every topic in the prompt ends with a decision line.
COPY_EARLIER_WORK_CHECK — Confirm the prompt names the earlier report it reuses, or states that none exists.
PIN_VERSIONS_BEFORE_ADVICE_CHECK — Verify the report names a version and release date for every tool it advises on.
TAG_EVERY_FINDING_CHECK — Verify every finding in the notes and the report carries one evidence tag.
TRACE_CAUSES_BEHIND_FAILURES_CHECK — Verify every failure in the report names its trigger and the cause behind it, each with its own evidence tag.
JUDGE_CAUSES_IN_CONTEXT_CHECK — Verify every kept cause names its context and why it fits the unit's target, and every dropped cause is listed with a reason.
CHECK_TOOL_SAW_INPUT_CHECK — Verify every tool run in the notes shows a non-zero file or case count.
KEEP_RAW_OUTPUT_CHECK — Verify every measured number in the report points to a script and a saved table or raw output file in the notes.
KEEP_INSTALLS_OUT_OF_NOTES_CHECK — Confirm the notes folder holds no `node_modules`, virtual environment, build output or clone.
RECHECK_REPORT_NUMBERS_CHECK — Confirm the number-check script lists no number that differs from its saved table.
ASK_FOR_ITEMS_ONCE_CHECK — Confirm the report states its findings once, as Items, and holds no second list of principles.
NAME_WHAT_STAYS_UNMEASURED_CHECK — Confirm the report holds a list of what was not measured.
