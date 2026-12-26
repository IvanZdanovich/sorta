"""PreToolUse guard: keep the default branch clean and every merge a squash.

Silent, and so free of tokens, until a command breaks a rule. Then it exits 2 and says what to run instead.
It reads the command's text, so a script that calls git is invisible to it. The server's branch rules are
the real lock on the default branch; this saves the agent from running into them.
"""

import json
import os
import re
import shlex
import subprocess
import sys

COMMITS = frozenset({"commit", "merge", "cherry-pick", "revert", "am", "rebase"})
WRAPPERS = frozenset({"env", "command", "time", "nohup", "exec"})
GIT_VALUE_OPTIONS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})
PUSH_VALUE_OPTIONS = frozenset({"-o", "--push-option", "--receive-pack", "--exec", "--repo"})
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2[ \t]*$", re.DOTALL | re.MULTILINE)
SEPARATOR = re.compile(r"[;&|()\n]+")
REDIRECT = re.compile(r"\d*[<>].*")


def segments(command):
    """The simple commands in a shell line, each as its words."""
    text = HEREDOC.sub(r"\3\n", command.replace("\\\n", " "))
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    words = []
    for token in lexer:
        if SEPARATOR.fullmatch(token):
            if words:
                yield words
            words = []
        elif not REDIRECT.fullmatch(token):
            words.append(token)
    if words:
        yield words


def ask_git(cwd, *args):
    done = subprocess.run(["git", "-C", cwd, *args], check=False, capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else ""


def short_flags(args, takes_value):
    """The letters of grouped short options, up to the first that takes a value."""
    letters = set()
    for arg in args:
        if arg == "--":
            break
        if re.match(r"-[A-Za-z]", arg):
            for letter in arg[1:]:
                letters.add(letter)
                if letter in takes_value:
                    break
    return letters


def push_problem(args, branch, protected):
    if "f" in short_flags(args, "o") or any(arg.startswith("--force") for arg in args):
        return "Force push. Merge the default branch into yours and push normally; the squash flattens it"
    if {"--all", "--mirror"} & set(args):
        return "A push of every branch reaches the default branch. Push one branch"
    names, skip = [], False
    for arg in args:
        if skip:
            skip = False
        elif arg in PUSH_VALUE_OPTIONS:
            skip = True
        elif not arg.startswith("-"):
            names.append(arg)
    for ref in names[1:] or [branch]:
        if ref.startswith("+"):
            return "Force push. Merge the default branch into yours and push normally; the squash flattens it"
        target = ref.split(":")[-1].removeprefix("refs/heads/")
        if (branch if target in ("HEAD", "@") else target) in protected:
            return "Push to the default branch. Push a work branch and open a pull request"
    return None


def git_problem(verb, args, branch, protected):
    if verb in ("commit", "push", "merge") and "--no-verify" in args:
        return "--no-verify skips the checks. Fix what the hook reports"
    if verb == "commit" and "n" in short_flags(args, "mFCct"):
        return "commit -n skips the checks. Fix what the hook reports"
    if verb in COMMITS and branch in protected and not {"--ff-only", "--abort", "--quit"} & set(args):
        return f"`git {verb}` on {branch}. Start a branch first; it carries your changes along"
    return push_problem(args, branch, protected) if verb == "push" else None


def merge_problem(words):
    if "pr" not in words or words[words.index("pr") + 1 :][:1] != ["merge"]:
        return None
    args = words[words.index("pr") + 2 :]
    if {"--help", "-h", "--disable-auto"} & set(args):
        return None
    letters = short_flags(args, "btFAR")
    if "--admin" in args:
        return "--admin goes around the branch rules. Meet them, or ask the user"
    if {"--merge", "--rebase"} & set(args) or letters & {"m", "r"} or not ("--squash" in args or "s" in letters):
        return "Pull requests are merged by squash only. Add --squash"
    return None


def protected_branches(cwd):
    """The default branch, or nothing when the repo has no remote to protect."""
    if not ask_git(cwd, "remote", "get-url", "origin"):
        return frozenset()
    head = ask_git(cwd, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").removeprefix("origin/")
    return frozenset({head}) if head else frozenset({"main", "master"})


def problem(command, cwd):
    switched = {}  # folder -> the branch an earlier part of this same command moved to
    for words in segments(command):
        while words and (words[0] in WRAPPERS or re.match(r"\w+=", words[0])):
            words = words[1:]
        if not words:
            continue
        name = os.path.basename(words[0])
        if name == "cd" and len(words) > 1:
            cwd = os.path.join(cwd, os.path.expanduser(words[1]))
        elif name == "gh":
            found = merge_problem(words)
            if found:
                return found
        elif name == "git":
            folder, rest = cwd, words[1:]
            while rest and rest[0].startswith("-"):
                if rest[0] == "-C" and len(rest) > 1:
                    folder = os.path.join(folder, os.path.expanduser(rest[1]))
                rest = rest[2:] if rest[0] in GIT_VALUE_OPTIONS else rest[1:]
            if not rest:
                continue
            verb, args = rest[0], rest[1:]
            folder = os.path.normpath(folder)
            if verb in ("switch", "checkout"):
                names = [arg for arg in args if not arg.startswith("-")]
                if names and "--" not in args:
                    switched[folder] = names[0]
            elif verb in COMMITS or verb == "push":
                protected = protected_branches(folder)
                branch = switched.get(folder) or ask_git(folder, "branch", "--show-current")
                found = protected and git_problem(verb, args, branch, protected)
                if found:
                    return found
    return None


def main():
    payload = json.load(sys.stdin)
    command = (payload.get("tool_input") or {}).get("command") or ""
    if not re.search(r"\b(?:git|gh)\b", command):
        return 0
    try:
        found = problem(command, payload.get("cwd") or os.getcwd())
    except ValueError:
        return 0  # not readable as shell words; the server's rules still hold
    if found:
        print(f"Blocked: {found}.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
