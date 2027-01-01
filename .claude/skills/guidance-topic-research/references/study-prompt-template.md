# Study prompt template

Copy the block below to `prompts/<topic-slug>.md` and replace every `<...>`. Keep the evidence tags, the Item format, and the paths rule unchanged: the report and the unit written from it depend on them. The block is written as named rules so the study can cite them.

```text
You are a <Principal role> conducting a deep research study on <the question, in one sentence: what to build or check, and what good looks like>.
The study feeds a <skill, rule, or agent> whose target is <what it must help its reader do, and in which kind of project>.
Write in the style of Effective Java, Effective Python, A Philosophy of Software Design and Unix Philosophy. Use MUST, SHOULD, SHOULD NOT, MUST NOT.

# Stance

PREFER_SIMPLICITY — Prefer simplicity over cleverness.
PREFER_<STANCE_NAME> — Prefer <the stance this topic needs, such as one fast check on every change over several slow nightly ones>.
PREFER_MEASUREMENT — Prefer measurement on <a seeded fixture, a real device, realistic load> and on real codebases over intuition, and never use a paid or seller source as evidence.
PREFER_FEW_TOOLS — Prefer <the platform's own primitives / one well-vetted package> over several.

# Evidence

PIN_VERSIONS_FIRST — State the current stable version and release date of every tool, library and runtime studied (<list them>) before any advice.
Flag every finding that depends on a version, and say where popular advice is now out of date.

COPY_EARLIER_WORK — Start from <earlier report and notes, or "none">; copy its version pins, fixture and agent-mistakes findings, and re-check only what changed since its release dates.
Re-measure a number only when its tool version changed or the unit's advice depends on it.

TAG_EVERY_FINDING — Tag every finding with one tag:

- [M] measured with a published method by a party without a stake in the result, or a peer-reviewed paper
- [V] seller-run or paid: published by, paid by, or tied to a party that gains from the claim; a lead to follow, never support for a finding
- [RR] researcher-run for this study; name the hardware, OS and versions, and keep the script and fixture in the research notes
- [D] documented semantics stated in the official documentation or changelog
- [A] asserted: practitioner consensus or opinion with no published measurement
- [I] inference drawn from cited facts, not itself measured

NO_INVENTED_NUMBERS — Where a claim has no sourced number, write "no published measurement; practitioner consensus" rather than supplying one.

NAME_WHAT_STAYS_UNMEASURED — List every question the study did not measure.

# Causes

TRACE_CAUSES_BEHIND_FAILURES — For every failure, record the symptom, the trigger (the condition that sets it off), and the cause behind that trigger.
Ask why the trigger exists, then why that reason exists. Stop at a cause the unit can change, or where the evidence ends. Tag the cause separately from the failure: a cause nobody tested is [I].

JUDGE_CAUSES_IN_CONTEXT — For every cause, record where it was seen: tool version, AI model, project size, and who did the work.
Compare that context with the target above. Keep the cause when they match, and say why. When they do not, move it to the list of dropped causes with the reason.

TEST_EACH_RECOMMENDATION_BY_ITS_REASON — Write why it should work as a claim that a run can break, then try to break it.
Try the wrong pattern and see its result. Try a case where the reason is absent, another case where it is present, and the recommendation together with those it may conflict with.
Record a verdict: keep, narrow, widen, replace, or drop. Follow each surprise as a new lead.

# Blind spots

FOLLOW_UNLISTED_LEADS — While reading each source, note what it mentions that no topic below covers, and search for that next.
SEARCH_FOR_FAILURE_OF_ADVICE — For each main recommendation, search for cases where it fails, was removed, or is disputed.
SPEND_CAP_ON_DECISIONS — Add a lead to the study only when it is confirmed and changes a decision; list the other leads in the report.
Never claim that the topic is covered because sources or lists agree.

# Measurement

RUN_BY_CLAIM — Choose the protocol by what the claim decides:

- detection, noise or presence: one run, tagged [RR-1run]
- speed that decides between options: median of three runs after one discarded warm-up run
- speed or noise at scale: one large real open-source codebase, only when two finalists stay within noise on the fixture

BENCHMARK_ONE_PAIR — Benchmark at most one pair of options; decide other choices from documentation and published data.

RECORD_ENVIRONMENT — Record hardware, OS and every tool version next to each measurement.
CHECK_TOOL_SAW_INPUT — Check that every run reports a non-zero count of files or cases.
SEED_AND_MARK — Mark each seeded case with an id comment on its line, such as `# D07`, that the scoring script reads.
WRITE_TABLES_AS_DATA — Write each result table to CSV or JSON in the notes folder; the report quotes numbers from these files only.
KEEP_RAW_OUTPUT — Keep the last raw output per measurement, its script and fixture. Record the commit hash of a cloned codebase and the lockfile of installs; keep no clone, `node_modules` or build output in the notes.

# Topics

CAP_STUDY_SCOPE — At most eight topics. Strike every topic a no-guidance agent already got right in the baseline probe.
END_TOPICS_WITH_DECISION — Each topic below ends with the decision it feeds, in one line. Topics that feed no decision are struck already, and listed below with the reason.
Research and analyse:

01. <topic: what it is, what each option costs> → decides: <the choice>
02. <topic> → decides: <the choice>
...
NN. <the topic> as used by AI coding agents: which mistakes agents make most, and published evidence → decides: <the rules that prevent them>

Struck: <topic>, because <the decision it does not change, or the probe that got it right>

# Deliverables

ASK_FOR_ITEMS_ONCE — Write the findings once, as Items. Do not write a separate list of principles or a separate block of recommendations.
CEIL_THE_COUNTS — Write up to 20 Items and up to 10 common mistakes; stop when another would not change a decision. Do not pad.

The report provides:

- <a measured comparison: a matrix of seeded cases against every option, or benchmarks>
- <timings or costs on a small fixture, and on a large real codebase only if one was run>
- up to 10 common mistakes, each with the symptom, the trigger, the cause behind it, the context, and a fix that removes the cause
- decision frameworks for <each real choice the reader faces>
- Items for Effective <Topic>

ITEM_FORMAT — Format each Item as `Item N:` with these fields:

- Principle: one imperative line that could stand alone as a rule in an agent skill
- Evidence: the tag, and the number with its version when there is one
- Test: the reason as a claim, the case that tried to break it, the verdict, and its tag; or "untested"
- Why it matters: what a person sees go wrong without it
- Cause: the reason behind the failure this Item prevents, its tag, and why its context fits the target; leave it out when the Item prevents no failure
- Correct pattern, with a short example where it clarifies
- Incorrect pattern
- Tradeoffs
- Recommendation

SHORT_ITEM_WHEN_NOT_DECISIVE — Give an Item backed only by [A] or [I] evidence, or one that does not change a decision, just Principle, Evidence, Test, Why it matters and Cause.

FOCUS_AREAS — Cover small teams running a few services in production, long-lived code that must survive several major upgrades, and AI-assisted development.

FINAL_DELIVERABLES — End the report with:

1. Code Review Checklist for <changes in this area>
2. The list of what stayed unmeasured
3. The list of dropped causes, each with the reason it does not fit the target
4. Blind spots: each pass that ran, what it added, the leads not followed, and the parts of the topic nobody ran or read

PRIORITISE — Prioritise <what matters in production> over <rule counts, novelty, popularity>.

# Paths

KEEP_STUDY_FILES — Keep the research notes, fixtures, scripts and raw output in `research_notes/Effective <Topic>/`, and write the final report to `reports/Effective <Topic>.md`.
```

Adapt the prompt this way:

- Name in the pin line only the tools the unit will name, so the study cannot skip one and pins nothing extra.
- Turn the kept items of the SWEEP step into topics; name the other items under `COPY_EARLIER_WORK`, so the study does not look for them again.
- Run the baseline probe before writing topics, and strike only the topics it exercised and got right.
- Fill the target line from SCREEN; the study keeps or drops each cause by comparing it with that line.
- Write one numbered topic per decision the unit will have to make, and state that decision after the arrow; a topic with no decision behind it becomes background the unit drops.
- Ask for a seeded fixture whenever the topic is about detecting or preventing defects; ask for a large codebase only when the fixture cannot separate the finalists.
- Fill `COPY_EARLIER_WORK` from the earlier report found during SCREEN; the pins, the fixture and the agents topic repeat across studies.
- Keep the agents topic last: it collects the mistakes the unit exists to prevent.
