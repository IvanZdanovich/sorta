---
name: pull-request-writing
description: Use when opening a pull request or writing, refreshing, or rewriting a pull request title and description, so the body fills `.github/pull_request_template.md` from the branch diff and reports only checks that ran. Not for branch names or commit messages, which the hooks of project-repository-setup check.
---

# Intent

Produce a pull request title and body that fill the repo template from the branch diff and claim only checks that actually ran.
When entries conflict or none applies, write "none" or "not tested" rather than a plausible line nobody verified.

# Steps

FLOW: LOCATE → READ → DRAFT → [CONFIRM] → PUBLISH → VALIDATE

LOCATE — Locate the base with `gh pr view --json baseRefName`, or the repo default branch for a new pull request, and open the template.
Done when the base branch and the template are both in hand, or the work stops to ask for the template. A wrong base pulls unrelated commits into the diff, and the body describes another branch's work.

READ — Read `git diff <base>...HEAD --stat` first, then the diff of each file that changes behaviour, then `git log <base>..HEAD`.
Done when each behaviour change and its intent is known. The stat shows where the weight sits, so the summary is not built around whichever file was opened last.

DRAFT — Draft each template heading from what READ found, keeping the body under 400 words excluding the checklist.
Done when every heading holds content or "none". Past 400 words reviewers skim, and the risk section at the bottom is the part that gets skipped.

CONFIRM — Confirm the title and body with the user, unless they already said to publish.
Done when the user approves the draft. A pull request is visible to the whole organisation the moment it exists, and a wrong description is read before it is fixed.

PUBLISH — Publish the body as a file with `gh pr create --title <title> --body-file <file>` or `gh pr edit <number> --body-file <file>`.
Done when `gh` prints the pull request URL. An inline `--body` string breaks on backticks and quotes in the shell, and the description ships mangled.

VALIDATE — Validate the pull request by running every check in `# Validation`, fixing each failure, and running them again until all pass.
Done when one full run passes every check.

# Reasoning Principles

TAKE_HEADINGS_FROM_TEMPLATE — Take every heading and its order from `.github/pull_request_template.md`, the file the `pull-request` template unit installs.
The template is what GitHub pre-fills for a human author too. If the agent chooses its own headings, they drift from it, and reviewers hunt for the risk section in a different place on every PR.

ASK_FOR_MISSING_TEMPLATE — Ask to run `ai-core add pull-request` when the template file is absent, before drafting anything.
The template gives the body its sections. If you draft without it, the body invents its own sections, and that shape gets copied as if it were the standard. The cost is a stop before any draft exists.

FOLLOW_REPO_OWN_TEMPLATE — Follow a repo's own template when ai-core reports that `.github/pull_request_template.md` was not installed by it.
The repo chose those sections on purpose. If you force the shared template over it, you destroy a file its owners maintain. The cost is a body that differs from repos using the shared template.

DESCRIBE_BRANCH_FROM_DIFF — Describe the branch from `git diff <base>...HEAD`, reading commit messages only for intent.
Commits record steps, including ones later reverted. If you build the body from them, it claims changes the branch no longer holds. The cost is a large diff to read on a long branch.

OPEN_SUMMARY_WITH_PROBLEM — Open the summary with the problem or goal, then the change that answers it.
The diff already shows what changed. If your summary only restates it, the reviewer has nothing to judge the change against.

GROUP_CHANGES_BY_BEHAVIOUR — Group changes by the behaviour they alter, naming files only under the behaviour they serve.
Behaviour groups show which change carries the risk. If you list file by file, you repeat the diff in prose and hide that risk. The cost is that a reviewer looking for one file must search the body.

LIST_ONLY_RUN_TESTS — List under testing only commands run in this session or by CI, each with its result, and write "not tested" otherwise.
A reviewer approves on the testing section. If you claim a test with no run behind it, their approval becomes a guess. The cost is a body that says "not tested" where the author is confident.

NAME_EVERY_RED_CHECK — Name every failing, skipped, or flaky check seen, with the reason, even when it looks unrelated.
A named reason tells the reviewer what the red check means. If you leave it unexplained, it blocks the merge or trains reviewers to ignore red checks. The cost is noise from failures that truly are unrelated.

PUT_BREAKS_UNDER_RISK — Put breaking changes, migrations, and version bumps under the risk heading, even when the summary mentions them.
Consumers read the risk section before upgrading. If you mention a break only in passing, it reaches them unannounced. The cost is the same break stated twice.

WRITE_NONE_FOR_EMPTY — Write "none" in a section the evidence cannot fill.
"none" is honest about missing evidence. If you add plausible filler, it reads as fact, and nobody can tell which lines were checked and which were guessed. The cost is a body that looks thin.

WRITE_OUTCOME_TITLE — Write the title as an imperative phrase under 72 characters naming the outcome.
The title is all anyone sees in the merge log or the release notes. If you use a branch name such as "Feature/update 1.0.0", it says nothing there. The cost is detail that 72 characters cannot hold, which moves to the summary.

REWRITE_BODY_ON_SCOPE_CHANGE — Rewrite the whole body when new commits change the scope, rather than appending an update note.
A rewritten body describes the pull request as it is now. If you append notes, the top still describes a pull request that no longer exists. The cost is that reviewers lose the earlier text, so add a comment saying what changed.

# Output Shape

KEEP_HEADINGS_VERBATIM — Keep the template's `##` headings exactly as written and in the same order, with short bullets under each.
Reviewers and tooling find sections by their names and order. If you rename or reorder a heading, you break the reviewer's scan and any tooling that reads sections by name.

REPLACE_TEMPLATE_HINTS — Replace each template `<!-- -->` hint with content rather than leaving it in the body.
If you leave the hints in, they bloat the raw markdown that email notifications and the API show.

TICK_ONLY_VERIFIED_BOXES — Tick a checklist box only for an item verified in this session.
A tick tells the reviewer that the item was done. If you tick by default, the checklist says nothing about which items were actually done. The cost is unticked boxes that a merge rule may block on.

# Validation

TEMPLATE_CHECK — Confirm the body carries every `##` heading of `.github/pull_request_template.md`, verbatim and in order.
COMMENT_CHECK — Confirm no `<!--` hint from the template remains in the body.
DIFF_CHECK — Verify every change the body names appears in `git diff <base>...HEAD`.
TESTING_CHECK — Confirm each testing line names a command that ran and its result, or reads "not tested".
RED_CHECK — Confirm every failing, skipped, or flaky check seen in the session is named with a reason.
RISK_CHECK — Confirm every breaking change and version bump appears under the risk heading.
TITLE_CHECK — Verify the title is imperative, under 72 characters, and names an outcome rather than a branch.
LENGTH_CHECK — Verify the body is under 400 words, excluding the checklist.
CHECKBOX_CHECK — Confirm every ticked box maps to something verified in this session.
APPROVAL_CHECK — Confirm the user approved the draft, or had already said to publish, before `gh` ran.
