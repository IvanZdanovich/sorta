---
name: ai-core-missing-skill-installation
description: Use when a task needs a skill, rule, or agent that is not installed, a subagent returns a needs-skill blocker, or no installed skill covers a language, framework, or kind of work. Finds, checks, and installs the unit from ai-core. Not for writing a unit; use claude-skill-writing.
---

# Intent

Give the agent doing a task the guidance it lacks, from the ai-core catalog, within the project's trust policy, and without waiting for a person except where the policy or a catalog review requires it.
When entries conflict or none applies, choose the step that installs less and that a person can still review.

# Steps

FLOW: NAME → SEARCH → INSPECT → ACQUIRE | RESEARCH → USE

NAME — Name the missing capability in catalog terms, and check the installed skills and rules for it.
Done when you hold two or three term sets, or an installed unit covers it and you go to USE.

SEARCH — Search the catalog with each term set, and pick the units whose descriptions fit.
Done when you hold the fitting units, or every search was empty or unfit and you go to RESEARCH.

INSPECT — Inspect each picked unit with `ai-core inspect <unit> --json`.
Done when you know its trust level, its reasons, and the units it requires.

ACQUIRE — Acquire the picked units with `ai-core acquire <unit> --json`, and commit what it installed.
Done when the units are installed and committed, or the user has the `approve_with` command for each held unit.

RESEARCH — Research the capability with guidance-researcher, then draft, validate, and propose the unit from its report.
Done when the draft passes the checkout's `uv run poe check`, a pull request is open, and the draft is installed here with `--from`. Start the unit with `ai-core new <kind> <name> --description "Use when …"` in the checkout, and follow its authoring skills for the unit's kind.

USE — Use the unit: call the skill through the Skill tool, or open a file its rule covers.
Done when the task goes on with the unit loaded. Report each unit acquired, held back, or drafted, with its pull request.

# Reasoning Principles

INSTALLED_SKILL_OR_RULE_BEFORE_CATALOG_SEARCH — Claude Code lists installed skills in every session, and a rule loads with its files.
Wrong: search first. You install a second unit for work the first one covers.
Check: no installed description fits the task.

CAPABILITY_AS_LANGUAGE_FRAMEWORK_KIND_OF_WORK — Use terms such as `python fastapi api` or `react e2e testing`, as catalog units do.
Wrong: search with the task's own words, such as a ticket title. You find nothing and start research that was not needed.
Check: the search terms hold no word from a ticket title.

AI_CORE_SEARCH_2_TO_3_TIMES_NARROW_TO_WIDE — Run `ai-core search <terms> --json`, ending with one or two words, such as `python test`; every term must match.
Wrong: search only `python cli argparse pytest`. You miss a Python testing skill that never says argparse.
Check: the last search used at most two words.

UNIT_CHOSEN_BY_DESCRIPTION_SITUATION_NOT_SHARED_WORD — The description is the unit's trigger.
Wrong: pick a unit for one shared word. It loads advice for another stack, and the agent follows it.
Check: each picked description names the task's situation.

AI_CORE_ACQUIRE_WITHIN_TRUST_POLICY — On `needs_approval`, ask the user to run its `approve_with` command, and continue without the unit.
Wrong: install it another way when approval is needed. A unit that ships scripts, is a hook, or grants itself tools then runs unapproved.
Check: every install by an agent went through `ai-core acquire`, or through `ai-core add` the user approved.
Why: `ai-core acquire <unit> --json` installs only what the project's trust policy allows; plain guidance installs at once.

ACQUIRED_UNIT_FILES_IN_OWN_COMMIT — It holds `.ai-core.json`, `.ai-core.lock.json`, and the new `.claude/` files.
Wrong: mix these files into a code commit. Nobody can review or revert the unit's arrival alone.
Check: Run `git log -1 --name-only` after each acquisition, and confirm the commit holds only ai-core files.

NO_SHELL_RETURNS_BLOCKED_NEEDS_SKILL_LINE — Return `blocked: needs-skill: <capability> — <why the task needs it>` to the caller.
Wrong: work on without the guidance. You return confident work in the wrong style.
Check: an agent that cannot run commands ended with this line.

NEW_UNIT_RESEARCHED_ONLY_AFTER_EMPTY_SEARCHES — An existing unit is ready and reviewed.
Wrong: research a unit that exists. The run is long, and its result needs a catalog review.
Check: every search came back empty or without a fitting description.

GUIDANCE_RESEARCHER_IN_FOREGROUND — Give it the capability, the project's stack, and the task; it holds no tool that writes.
Wrong: run it in the background. A headless session stops it ten minutes after its last turn, losing the study.
Check: the report arrived before the draft was started.
Why: the researcher reads the web, so a web page cannot steer it into changing files.

DRAFT_IN_AI_CORE_CHECKOUT_NOT_UNMANAGED_IN_CLAUDE — Use `../ai-core` if it exists, or clone the `source` in `.ai-core.json` there.
Wrong: write an unmanaged file under `.claude/`. Nobody updates or reviews it, and it blocks the published unit from installing later.
Check: no new file under `.claude/` is missing from `.ai-core.lock.json`.

DRAFT_PUBLISHED_ONLY_BY_PR_A_PERSON_MERGES — Every project installs from the catalog, and every agent follows what it says.
Wrong: merge your own draft. Text an agent took from web pages reaches every project unchecked.
Check: each drafted unit has an open pull request and was not merged by an agent.

DRAFT_USED_LOCALLY_BY_ADD_FROM_CHECKOUT — Install it with `ai-core add <unit> --from <checkout>`, so the task goes on.
Wrong: wait for the merge. The task stands still for a review that may take days.
Check: the task used the draft, and the switch to the release is noted.
Why: the unit stays on the checkout until it is removed and added again. After the merge, run `ai-core remove <unit>` and `ai-core add <unit>`.

RELOAD_SKILLS_WHEN_CLAUDE_SKILLS_FOLDER_IS_NEW — Ask the user to run `/reload-skills` when an install reports that it created `.claude/skills/`.
Wrong: skip the reload. The new skill exists on disk but no agent can call it.
Check: the new skill is in the session's list.

# Output Shape

ONE_LINE_PER_UNIT_ACQUIRED_HELD_BACK_OR_DRAFTED — Give its id and version, as below.
Wrong: mention only what was installed. The user does not learn what still waits for approval.
Check: every unit touched has a line.
Why: The caller and the user learn from this what changed in `.claude/` and what still waits for them.

```text
acquired skills/python-fastapi-development@1.2.0
held back skills/python-test-driven-development@1.0.0 — ships scripts; approve with `ai-core add python-test-driven-development`
drafted skills/grpc-api-development — https://github.com/<org>/ai-core/pull/42
```

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
