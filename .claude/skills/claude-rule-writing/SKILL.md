---
name: claude-rule-writing
description: Use when creating, updating, renaming, or pruning `.claude/rules/**/*.md` files — deciding what a rule holds, ordering its steps, scoping its paths, naming it, and checking it. Not for skills or subagents; use claude-skill-writing or claude-subagent-writing.
---

# Intent

Produce rules that tell the agent what to do in one kind of file, load only with that file, and are named so a reader knows the file kind from the name alone.
When entries conflict or none applies, choose the narrower scope and the reading that keeps fewer, sharper points.

# Steps

FLOW: READ → SCREEN → [ORDER] → COMPRESS → MERGE → NAME → VALIDATE ↺ COMPRESS

READ — Read `.claude/rules/guidance-files.md` before you write the first point.
Done when you know the point format, the section order, and the checks. The rule loads by itself when you read, write, or edit a matching file. For a new file, that is after the first draft.

SCREEN — Screen each piece of guidance, after you look for missing pieces with `references/rule-point-reason-tests-and-blind-spot-passes.md`.
Done when each piece, old points included, was tested by its own reason, then kept, changed, dropped, or sent elsewhere. Would a capable agent get it wrong without help? If not, drop it. Can a file pattern name its files? If not, write a skill. Can a linter or a hook check it? If yes, send it there. Is it background with no edit behind it? If yes, put it in `docs/`. Stop if nothing is kept.

ORDER — Order the kept pieces into `# Steps` wherever one edit must come before another.
Done when every piece that says first, then, before, or after is a step, or the rule has no Steps. Does an edit fail or cause harm when done before another? If yes, make each a step. If not, keep it a principle.

COMPRESS — Compress each kept piece into one point that names an action in the matched file, as in the example below.
Done when every key passes `KEY_NAMES_EXACT_CONSTRUCT_TO_SET_IN_FILE`. In the example, background hid the edit.

```text
Before:
CACHE_THROUGH_SETUP_ACTIONS — Cache dependencies through `actions/setup-node` with `cache:`, which keys on the lockfile.
One setting caches npm, Yarn, and pnpm. From v6, `setup-node` also caches npm by itself when `packageManager`
names npm. Caches unused for 7 days are evicted, and each repository gets 10 GB.

After:
SETUP_NODE_PACKAGE_MANAGER_CACHE_FALSE_IN_PUBLISH_JOBS — From v6, it caches npm by itself when `packageManager` names npm.
Wrong: leave it on. The release job restores a cache that a pull request build could have written.
Check: each job that publishes sets `package-manager-cache: false`.
```

MERGE — Merge points that overlap or conflict, inside the rule and with other rules, skills, and CLAUDE.md, into one owner.
Done when no two points say the same thing or contradict each other, and every former copy elsewhere is a one-line pointer.

NAME — Name the file and write its `paths` globs with `references/rule-filename-and-paths-glob-frontmatter.md`, then list the files each glob matches.
Done when the listing shows every target and no unrelated file. If you skip the listing, a glob fires on half the repo or matches nothing, and the rule never loads.

VALIDATE — Validate the rule by running every check in `# Validation`, fixing each failure, and running them again.
Done when one full run passes every check. Return to COMPRESS when a fix changes what a point means.

# References

Testing a point by its reason, or finding missing ones: `references/rule-point-reason-tests-and-blind-spot-passes.md`
Checking a claim, choosing how firmly to word it, or running a trial: `references/rule-claim-checking-wording-strength-and-trials.md`
Choosing the scope, filename, frontmatter, or a glob: `references/rule-filename-and-paths-glob-frontmatter.md`

# Reasoning Principles

RULE_ONLY_FOR_CONVENTION_TRUE_ON_EVERY_EDIT_OF_ONE_FILE_KIND — A workflow belongs in a skill, and a repo overview in `docs/`.
Wrong: put a workflow in a rule. It loads on every matching file read and says nothing about the file in hand.
Check: each point is specific to files that one glob can name.

POINT_ONLY_WHERE_CAPABLE_AGENT_FAILS_ON_THIS_FILE_KIND — Keep a surprising result, a version trap, a silent failure, or a project choice.
Wrong: restate the official docs. Every matching read loads a line that changes nothing.
Check: no point states what a capable agent does on these files without being told.

RULE_LOADS_ON_READ_WRITE_OR_EDIT_NOT_ON_SHELL_OR_COMMIT — For a new file, it arrives with the first write.
Wrong: rely on it for a new file's first draft. Two of four first writes ignored the rule, and the agent repaired them in a second edit.
Check: guidance needed before a file exists is in a skill, or the skill says to read a matching file first.
Why: after reading a neighbouring file first, four of four first writes followed the rule.

MAIN_TASK_OF_REPO_GETS_DETAILED_RULES_NOT_ONE_SKILL — In a test automation repo, test files deserve rules of their own.
Wrong: cover them with one general skill. The work the repo exists for gets the least exact guidance.
Check: the files the repo mostly produces have a path-scoped rule.

LINTABLE_PATTERN_IN_LINT_RULE_WITH_REASON_AND_FIX — A lint rule fails the build, while prose holds only while the model notices it.
Wrong: cut a checkable point without writing its lint rule. Nothing guards it any more.
Check: no point states a pattern that a linter could find.

STEP_ONLY_IF_WRONG_ORDER_CAUSES_DEFECT — Building an index before the transactions it waits on have ended is such an order.
Wrong: turn order-free conventions into steps. The list hides the steps whose order matters.
Check: each step names the defect its order prevents, and no principle repeats a step.

KEY_NAMES_EXACT_CONSTRUCT_TO_SET_IN_FILE — Name the key, flag, call, or command, as in `persist-credentials: false`.
Wrong: write "safe checkout settings" or "keep builds fast". The agent guesses which line is meant, or edits nothing.
Check: each point names a value, a line, or a construct that a search of the file can find.

CONVENTION_HAS_ONE_OWNER_ACROSS_RULES_CLAUDE_MD_DOCS — Elsewhere, leave a one-line pointer; a skill may repeat it, because it must work alone.
Wrong: keep copies. They drift apart, and the agent follows whichever it read last.
Check: no point repeats or contradicts `~/.claude/rules/`, CLAUDE.md, or an installed rule or skill for the same files.
Why: none of these files wins a conflict, so the agent may follow a different one each session.

SKILL_WORKFLOW_NAMED_IN_ONE_LINE — "Load the write-commands skill before adding a command" is the whole entry.
Wrong: spell the workflow out. The rule now owns a second copy of it.
Check: a rule names a skill's workflow and never describes it.

# Output Shape

RULE_INTENT_1_TO_2_SENTENCES_MAX_40_WORDS — Rules meet other rules on the same files, as migration and schema rules do.
Wrong: state no way to lean. The agent settles the conflict by chance.
Check: `# Intent` names the result in the matched file, then the way to lean.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the rule passes the `Check:` line of every point here and in the reference files.
STYLE_CHECK — Run every check in `.claude/rules/guidance-files.md` on the rule, and confirm each one passes.
BUILD_CHECK — Run `npm run validate` in a repo that defines it, and confirm it reports no problem.
