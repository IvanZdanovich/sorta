"""Git rules as git hooks: silent until a rule is broken, then one line that says what to do.

    check_git_rules.py commit                          no commit on the default branch, no secret files
    check_git_rules.py message [--conventional] FILE   a short subject and a body of at most three lines
    check_git_rules.py push                            a well-named work branch, not the default one, not forced

`ai-core setup` installs this file and lists it in `.pre-commit-config.yaml`. `--conventional`
asks for subjects such as `fix: Stop the login loop`. A repo with no remote has no default
branch to protect, and the first commit and the first push of that branch always pass.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

TYPES = ("feature", "feat", "fix", "refactor", "docs", "test", "chore")
BRANCH = re.compile(rf"(?:{'|'.join(TYPES)})/(?:\d+-)?[a-z0-9]+(?:-[a-z0-9]+){{1,4}}")
PREFIX = re.compile(r"[a-z]+(?:\([^)]*\))?!?: ")
SECRET = re.compile(
    r"(?:^|/)(?:\.env(?:\.(?!example$|sample$|template$)[^/]*)?|id_(?:rsa|dsa|ecdsa|ed25519)|credentials\.json"
    r"|settings\.local\.json|[^/]+\.(?:pem|key|p12|pfx|keystore|jks))$"
)
TRAILER = re.compile(r"[A-Z][\w-]+-[Bb]y: ")
SCISSORS = re.compile(r"^# -+ >8 -+$.*", re.DOTALL | re.MULTILINE)
SUBJECT_LENGTH = 72
BODY_LINES = 3


def ask_git(*args):
    done = subprocess.run(["git", *args], check=False, capture_output=True, text=True, encoding="utf-8")
    return done.stdout.strip() if done.returncode == 0 else ""


def list_protected_branches():
    if not ask_git("remote", "get-url", "origin"):
        return ()
    head = ask_git("symbolic-ref", "--short", "refs/remotes/origin/HEAD").removeprefix("origin/")
    return (head,) if head else ("main", "master")


def find_commit_problem():
    branch = ask_git("branch", "--show-current")
    if branch in list_protected_branches() and ask_git("rev-parse", "-q", "--verify", "HEAD"):
        return f"You are on {branch}. Run `git switch -c <type>/<two-to-five-words>`; it takes your changes along."
    added = ask_git("diff", "--cached", "--name-only", "--diff-filter=A", "-z").split("\0")
    secret = [name for name in added if SECRET.search(name)]
    if secret:
        names = " ".join(secret)
        return f"These look like secrets: {names}. Run `git restore --staged {names}` and add them to .gitignore."
    return None


def find_subject_problem(subject, conventional):
    prefix = PREFIX.match(subject)
    words = subject[prefix.end() :] if prefix else subject
    if len(subject) > SUBJECT_LENGTH:
        return f"The subject is {len(subject)} characters, over {SUBJECT_LENGTH}. Name the one main change."
    if conventional and not prefix:
        return "Start the subject with its type, such as `fix: Stop the login loop`."
    if prefix and not conventional:
        return f"Drop the prefix `{prefix[0].strip()}`; the branch name carries the type."
    if not words or words.endswith(".") or re.search(r"(?<!\w)#\d+", words):
        return "The subject needs words, no full stop at the end, and no issue number."
    if not conventional and re.match(r"[a-z]+(?: |$)", words):
        return "Start the subject with a capital letter, as an order: `Stop the login loop`."
    return None


def find_message_problem(text, conventional):
    lines = [line for line in SCISSORS.sub("", text).splitlines() if not line.startswith("#")]
    subject, _, body = "\n".join(lines).strip().partition("\n")
    # Git writes these messages itself, or squashes them away later.
    if ask_git("rev-parse", "-q", "--verify", "MERGE_HEAD") or re.match(r"Revert \"|(?:fixup|squash|amend)! ", subject):
        return None
    said = [line for line in body.splitlines() if line.strip() and not TRAILER.match(line)]
    if len(said) > BODY_LINES:
        return f"The body is {len(said)} lines, over {BODY_LINES}. Say only why; the diff shows what."
    return find_subject_problem(subject.strip(), conventional)


def find_push_problem(branch, commit):
    """`branch` is the name on the remote and `commit` what it would point to, as pre-commit passes them."""
    known = ask_git("rev-parse", "-q", "--verify", f"refs/remotes/origin/{branch}")
    if branch in list_protected_branches():
        return f"{branch} takes changes by pull request only. Push a work branch and open one." if known else None
    if known and ask_git("merge-base", known, commit) != known:
        return "This push drops commits that are on the remote. Run `git merge` on the remote branch, then push again."
    if not BRANCH.fullmatch(branch):
        return (
            f"Branch {branch} is not <type>/<two to five lowercase words with hyphens>, such as fix/login-loop. "
            f"Types: {', '.join(TYPES)}. Rename it with `git branch -m <name>`."
        )
    return None


def main(argv):
    step, *rest = argv or [""]
    if step == "commit":
        problem = find_commit_problem()
    elif step == "message" and rest:
        problem = find_message_problem(Path(rest[-1]).read_text(encoding="utf-8"), "--conventional" in rest)
    elif step == "push":
        target = os.environ.get("PRE_COMMIT_REMOTE_BRANCH", "")
        # A tag has no branch rules.
        is_branch = target.startswith("refs/heads/")
        commit = os.environ.get("PRE_COMMIT_TO_REF", "HEAD")
        problem = find_push_problem(target.removeprefix("refs/heads/"), commit) if is_branch else None
    else:
        problem = "usage: check_git_rules.py commit | message [--conventional] FILE | push"
    if problem:
        print(problem, file=sys.stderr)
    return 1 if problem else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
