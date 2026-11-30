#!/usr/bin/env python3
"""revert_item.py - undo one item's work back to <base>, keeping the plan file.

Used between attempts of the per-item loop: the next attempt starts from a clean
<base>, while PLAN.md (attempt count, notes) survives. Removes commits made since
<base>, tracked changes, and untracked files; ignored files (node_modules, .venv)
are left alone.

Usage:
    python3 revert_item.py <base-sha> [--keep PATH ...]     (default --keep PLAN.md)

Run from inside the work tree. Exit 0 = tree matches <base> except the kept paths;
1 = it still differs; 2 = git error (e.g. bad <base>). Stdlib only, Python 3.8+.
"""

import argparse
import subprocess
import sys


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="revert_item.py")
    parser.add_argument("base")
    parser.add_argument("--keep", action="append", default=None,
                        help="path to preserve (repeatable; default PLAN.md)")
    args = parser.parse_args(argv)
    keep = args.keep or ["PLAN.md"]

    if git("rev-parse", "--verify", "--quiet", args.base + "^{commit}").returncode != 0:
        print("revert_item.py: not a commit: %s" % args.base, file=sys.stderr)
        return 2

    excludes = [":(exclude)%s" % k for k in keep]
    steps = [
        ["reset", "-q", "--soft", args.base],
        ["restore", "-q", "--source=" + args.base, "--staged", "--worktree", "--", "."] + excludes,
        ["clean", "-fdq"] + [x for k in keep for x in ("-e", k)],
    ]
    for step in steps:
        proc = git(*step)
        if proc.returncode != 0:
            print("revert_item.py: git %s failed: %s" % (step[0], proc.stderr.strip()), file=sys.stderr)
            return 2

    left = git("status", "--porcelain", "--", ".", *excludes).stdout.strip()
    if left:
        print("revert_item.py: tree still differs from base:\n" + left, file=sys.stderr)
        return 1
    print("reverted to %s (kept: %s)" % (args.base[:12], ", ".join(keep)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
