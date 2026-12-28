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

PR_HEADINGS_AND_ORDER_FROM_REPO_TEMPLATE — The file is `.github/pull_request_template.md`, which the `pull-request` template unit installs.
Wrong: choose your own headings. They drift from the template, and reviewers hunt for the risk section in a different place on every PR.
Check: every heading of the body is in the template.

NO_TEMPLATE_ASK_FOR_AI_CORE_ADD_PULL_REQUEST — Ask to run `ai-core add pull-request` before drafting anything.
Wrong: draft without it. The body invents its own sections, and that shape gets copied as if it were the standard.
Check: the template file exists before the draft.

REPO_OWN_TEMPLATE_WINS_OVER_SHARED_ONE — Follow it when ai-core reports that it did not install `.github/pull_request_template.md`.
Wrong: force the shared template over it. You destroy a file its owners maintain.
Check: the repo's own template file is unchanged.

BODY_FROM_GIT_DIFF_BASE_HEAD_NOT_COMMIT_MESSAGES — Read commit messages only for intent; commits record steps, including ones later reverted.
Wrong: build the body from them. It claims changes the branch no longer holds.
Check: every change the body names appears in `git diff <base>...HEAD`.

SUMMARY_STARTS_WITH_PROBLEM_THEN_CHANGE — The diff already shows what changed.
Wrong: your summary only restates it. The reviewer has nothing to judge the change against.
Check: the first sentence names the problem or goal.

CHANGES_GROUPED_BY_BEHAVIOUR_NOT_BY_FILE — Name a file only under the behaviour it serves.
Wrong: list file by file. You repeat the diff in prose and hide that risk.
Check: each group says what behaves differently.

TESTING_LISTS_ONLY_COMMANDS_RUN_WITH_RESULT — List commands run in this session or by CI.
Wrong: claim a test with no run behind it. Their approval becomes a guess.
Check: each testing line names a command and its result, or reads "not tested".

EVERY_FAILING_SKIPPED_OR_FLAKY_CHECK_NAMED_WITH_REASON — Name it even when it looks unrelated.
Wrong: leave it unexplained. It blocks the merge or trains reviewers to ignore red checks.
Check: every red check seen in the session is in the body.

BREAK_MIGRATION_AND_VERSION_BUMP_UNDER_RISK — Repeat it there even when the summary mentions it; consumers read the risk section before upgrading.
Wrong: mention a break only in passing. It reaches them unannounced.
Check: every breaking change and version bump is under the risk heading.

EMPTY_SECTION_SAYS_NONE — "none" is honest about missing evidence.
Wrong: add plausible filler. It reads as fact, and nobody can tell which lines were checked and which were guessed.
Check: no section holds text the evidence does not support.

TITLE_IMPERATIVE_OUTCOME_UNDER_72_CHARACTERS — The title is all anyone sees in the merge log or the release notes.
Wrong: use a branch name such as "Feature/update 1.0.0". It says nothing there.
Check: the title names an outcome, not a branch.

BODY_REWRITTEN_WHOLE_WHEN_SCOPE_CHANGES — Add a comment that says what changed, because reviewers lose the earlier text.
Wrong: append notes. The top still describes a pull request that no longer exists.
Check: no update note is appended to the body.

# Output Shape

TEMPLATE_HEADINGS_VERBATIM_WITH_SHORT_BULLETS — Reviewers and tooling find sections by the names and order of the `##` headings.
Wrong: rename or reorder a heading. You break the reviewer's scan and any tooling that reads sections by name.
Check: the headings match the template word for word.

TEMPLATE_HTML_COMMENT_HINTS_REPLACED — A hint looks like `<!-- -->`.
Wrong: leave the hints in. They bloat the raw markdown that email notifications and the API show.
Check: no `<!--` remains in the body.

CHECKBOX_TICKED_ONLY_IF_VERIFIED_THIS_SESSION — A tick tells the reviewer that the item was done.
Wrong: tick by default. The checklist says nothing about which items were actually done.
Check: every ticked box maps to something verified in this session.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used.
TEMPLATE_CHECK — Confirm the body carries every `##` heading of `.github/pull_request_template.md`, verbatim and in order.
LENGTH_CHECK — Verify the body is under 400 words, excluding the checklist.
APPROVAL_CHECK — Confirm the user approved the draft, or had already said to publish, before `gh` ran.
