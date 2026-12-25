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

PREFER_INSTALLED_UNITS — Prefer a skill or rule already installed whose description fits, before searching the catalog.
Claude Code lists installed skills in every session, and a rule loads with its files. If you search first, you install a second unit for work the first one covers.

NAME_CAPABILITY_IN_CATALOG_TERMS — Name the missing capability by its language, framework, and kind of work, such as `python fastapi api` or `react e2e testing`.
Catalog units are named and described that way. If you search with the task's own words, such as a ticket title, you find nothing and start research that was not needed.

SEARCH_SEVERAL_TERM_SETS — Search with `ai-core search <terms> --json` two or three times, from the narrowest terms to the widest, ending with one or two words such as `python test`.
A search needs every term to match. If you search only `python cli argparse pytest`, you miss a Python testing skill that never says argparse. The cost is a few seconds per search, and a wide search returns units you must read.

FIT_BY_DESCRIPTION — Fit each unit by its description, choosing one only when the description names the task's situation, never for a matching word alone.
The description is the unit's trigger. If you pick a unit for one shared word, it loads advice for another stack, and the agent follows it.

ACQUIRE_WITHIN_POLICY — Acquire units with `ai-core acquire <unit> --json`, which installs only what the project's trust policy allows.
Plain guidance installs at once. A unit that ships scripts, is a hook, or grants itself tools returns `needs_approval`; ask the user to run its `approve_with` command, and continue without it meanwhile.

COMMIT_ACQUIRED_UNITS_ALONE — Commit `.ai-core.json`, `.ai-core.lock.json`, and the new `.claude/` files in a commit of their own.
A commit of their own lets a unit's arrival be reviewed or reverted alone. If you mix these files into code commits, that is no longer possible. The cost is one more commit on the branch.

ASK_CALLER_WITHOUT_A_SHELL — Ask the caller by returning `blocked: needs-skill: <capability> — <why the task needs it>` when you cannot run commands.
An agent without a shell cannot search or install. If you do not return that line, you work without the guidance and return confident work in the wrong style.

RESEARCH_ONLY_WHEN_NOTHING_FITS — Research a new unit only after every search came back empty or without a fitting description.
A unit that already exists is ready and reviewed. If you research one anyway, the research takes a long run and its result needs a catalog review.

DELEGATE_STUDY_TO_RESEARCHER — Delegate the study to the guidance-researcher agent in the foreground, with the capability, the project's stack, and the task that needs it.
The researcher reads the web and holds no tool that writes, so a web page cannot steer it into changing files. The draft depends on its report. If you run it in the background, a headless session stops it ten minutes after its last turn, losing the study.

DRAFT_NEW_UNITS_IN_CATALOG — Draft a new unit in an ai-core checkout, never as an unmanaged file under `.claude/`.
Use `../ai-core` if it exists, or clone the `source` in `.ai-core.json` there. If you write an unmanaged file instead, it is never updated or reviewed, and it blocks the published unit from installing later.

PUBLISH_DRAFTS_ONLY_BY_REVIEW — Publish a draft only by a pull request to ai-core, which a person merges.
Every project installs from the catalog, and every agent follows what it says. A unit written by an agent from web pages needs a human check before it reaches them.

USE_DRAFT_LOCALLY_MEANWHILE — Use the draft in this project meanwhile, installed with `ai-core add <unit> --from <checkout>`, so the task goes on.
The unit stays on the checkout until it is removed and added again. After the merge, run `ai-core remove <unit>` and `ai-core add <unit>` to move to the release.

RELOAD_SKILLS_WHEN_TOLD — Reload skills when an install reports that it created `.claude/skills/`, by asking the user to run `/reload-skills`.
Claude Code watches only the skills folders that existed when the session started. If you skip the reload, the new skill exists on disk but no agent can call it.

# Output Shape

REPORT_EACH_UNIT — Report each unit on one line at the end: its id and version, and whether it was installed, held back for approval, or drafted.
The caller and the user learn from this what changed in `.claude/` and what still waits for them.

```text
acquired skills/python-fastapi-development@1.2.0
held back skills/python-test-driven-development@1.0.0 — ships scripts; approve with `ai-core add python-test-driven-development`
drafted skills/grpc-api-development — https://github.com/<org>/ai-core/pull/42
```

# Validation

ACQUIRE_WITHIN_POLICY_CHECK — Confirm every install by an agent went through `ai-core acquire`, or through `ai-core add` the user approved.
COMMIT_ACQUIRED_UNITS_ALONE_CHECK — Run `git log -1 --name-only` after each acquisition, and confirm the commit holds only ai-core files.
DRAFT_NEW_UNITS_IN_CATALOG_CHECK — Confirm no new file under `.claude/` is missing from `.ai-core.lock.json`.
PUBLISH_DRAFTS_ONLY_BY_REVIEW_CHECK — Confirm each drafted unit has an open pull request and was not merged by an agent.
