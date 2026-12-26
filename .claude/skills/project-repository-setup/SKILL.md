---
name: project-repository-setup
description: Use when starting a project, or adding a missing license, README, lint config, or git hooks to an existing one. One command writes them. Not for tuning lint rules; use python-static-analysis-setup or javascript-static-analysis-setup.
---

Create the stack's own files first, such as with `uv init` or `npm init`. Then run this in the project's root:

```bash
ai-core setup --description "<what it does and for whom>" --license <mit|apache-2.0|proprietary> --owner "<name>"
```

It writes only what is missing, so it is safe to run again. Git hooks then check each commit and push, and say what to fix.

Ask the user which license they want. Without an answer, leave `--license` out: a public license cannot be taken back.

Run `uvx pre-commit run --all-files`, and fix what it finds. Add the test and type-check commands as `pre-push` hooks in `.pre-commit-config.yaml`.

When the user agrees, make GitHub match:

```bash
gh repo edit --description "<the same text>" --enable-squash-merge --enable-merge-commit=false --enable-rebase-merge=false --delete-branch-on-merge
```
