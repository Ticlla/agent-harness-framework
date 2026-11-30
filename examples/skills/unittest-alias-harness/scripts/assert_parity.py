#!/usr/bin/env python3
"""assert_parity.py - fidelity proxy gate: no assertion lost or added in a migrated file.

Usage: python3 assert_parity.py <base-sha> <file>

Counts `self.assert*(` and `self.fail*(` calls in <file> at <base> and now; exit 0 if
equal, 1 if they differ (both counts printed), 2 on a git/usage error. A rename of the
called method keeps the count; dropping or merging an assertion does not.
Run from the target repo root. Stdlib only, Python 3.8+.
"""

import re
import subprocess
import sys
from pathlib import Path

ASSERTION = re.compile(r"\bself\.(?:assert\w*|fail\w*)\(")


def main(argv):
    # UTF-8 I/O everywhere: on Windows a piped stdin/stdout defaults to the ANSI code page, so
    # non-ASCII text (§, —, file names) would reach UTF-8 readers (agents, tests) as invalid bytes.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if len(argv) != 3:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    base, path = argv[1], argv[2]
    proc = subprocess.run(["git", "show", "%s:%s" % (base, path)], capture_output=True)
    if proc.returncode != 0:
        print("assert_parity.py: %s" % proc.stderr.decode(errors="replace").strip(), file=sys.stderr)
        return 2
    before = len(ASSERTION.findall(proc.stdout.decode("utf-8")))
    try:
        after = len(ASSERTION.findall(Path(path).read_text(encoding="utf-8")))
    except OSError as exc:
        print("assert_parity.py: %s" % exc, file=sys.stderr)
        return 2
    if before != after:
        print("BLOCK: %s has %d assertion call(s), %d at %s" % (path, after, before, base[:12]))
        return 1
    print("OK: %s keeps its %d assertion call(s)" % (path, after))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
