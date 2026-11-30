#!/usr/bin/env python3
"""scope_lock.py - fail if anything changed since <base> outside the allowed paths.

The scope-lock gate from gate-rules.md §4 as a portable script: it sees changes
already committed since <base>, staged and unstaged changes, untracked files, and
both sides of a rename; paths come NUL-separated, so spaces and non-ASCII names
are matched as-is.

Usage:
    python3 scope_lock.py <base-sha> --allow REGEX [--allow REGEX ...]

Each REGEX is matched (re.search) against repo-relative paths, e.g.
    --allow '^tests/' --allow '^PLAN\\.md$'

Exit 0 = in scope; 1 = out-of-scope changes (listed); 2 = git error (e.g. bad <base>).
Stdlib only, Python 3.8+.
"""

import argparse
import re
import subprocess
import sys


def git_paths(*args, cwd=None):
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace").strip())
    return [p.decode("utf-8", "surrogateescape") for p in proc.stdout.split(b"\0") if p]


def main(argv=None):
    # UTF-8 I/O everywhere: on Windows a piped stdin/stdout defaults to the ANSI code page, so
    # non-ASCII text (§, —, file names) would reach UTF-8 readers (agents, tests) as invalid bytes.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="scope_lock.py")
    parser.add_argument("base")
    parser.add_argument("--allow", action="append", required=True, help="allowed path regex (repeatable)")
    args = parser.parse_args(argv)
    try:
        allowed = [re.compile(a) for a in args.allow]
    except re.error as exc:
        print("BLOCK: invalid --allow regex: %s" % exc, file=sys.stderr)
        return 2

    try:
        top_proc = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if top_proc.returncode != 0:
            raise RuntimeError(top_proc.stderr.strip() or "not a git repository")
        top = top_proc.stdout.strip()
        changed = git_paths("diff", "--name-only", "--no-renames", "-z", args.base, cwd=top)
        untracked = git_paths("ls-files", "--others", "--exclude-standard", "--full-name", "-z", cwd=top)
    except RuntimeError as exc:
        print("BLOCK: cannot compute changes since %s: %s" % (args.base, exc))
        return 2

    out_of_scope = sorted(p for p in set(changed) | set(untracked)
                          if not any(rx.search(p) for rx in allowed))
    if out_of_scope:
        print("BLOCK: out-of-scope changes:")
        for p in out_of_scope:
            print("  " + p)
        return 1
    print("OK: scope lock (%d changed path(s), all allowed)" % len(set(changed) | set(untracked)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
