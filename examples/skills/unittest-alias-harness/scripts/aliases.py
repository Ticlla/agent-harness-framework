#!/usr/bin/env python3
"""aliases.py - worklist and gate for the unittest-alias-harness.

Usage:
    python3 aliases.py list          git-tracked tests/**/*.py that call a removed alias (the worklist)
    python3 aliases.py check FILE    gate: exit 1 if FILE still calls a removed alias

Deliberately independent of the delegate's mapping: the gate only knows which names
must be gone, so a delegate bug cannot hide behind its own table.
Run from the target repo root. Stdlib only, Python 3.8+.
"""

import re
import subprocess
import sys
from pathlib import Path

# unittest aliases removed in Python 3.12 (deprecated since 3.2).
REMOVED = [
    "assertEquals", "assertNotEquals", "assertAlmostEquals", "assertNotAlmostEquals",
    "failUnlessEqual", "failIfEqual", "failUnlessAlmostEqual", "failIfAlmostEqual",
    "failUnless", "failIf", "failUnlessRaises", "assert_",
    "assertRegexpMatches", "assertNotRegexpMatches", "assertRaisesRegexp",
    "assertDictContainsSubset",
]
CALL = re.compile(r"\bself\.(%s)\(" % "|".join(sorted(REMOVED, key=len, reverse=True)))


def hits(path):
    text = Path(path).read_text(encoding="utf-8")
    return [(text.count("\n", 0, m.start()) + 1, m.group(1)) for m in CALL.finditer(text)]


def main(argv):
    # UTF-8 I/O everywhere: on Windows a piped stdin/stdout defaults to the ANSI code page, so
    # non-ASCII text (§, —, file names) would reach UTF-8 readers (agents, tests) as invalid bytes.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if len(argv) >= 2 and argv[1] == "list":
        proc = subprocess.run(["git", "ls-files", "-z", "--", "tests/*.py"], capture_output=True)
        if proc.returncode != 0:
            print("aliases.py: git ls-files failed: %s" % proc.stderr.decode(errors="replace"), file=sys.stderr)
            return 2
        files = sorted(p.decode("utf-8") for p in proc.stdout.split(b"\0") if p)
        for f in files:
            if hits(f):
                print(f)
        return 0
    if len(argv) == 3 and argv[1] == "check":
        try:
            found = hits(argv[2])
        except OSError as exc:
            print("aliases.py: %s" % exc, file=sys.stderr)
            return 2
        for line, name in found:
            print("%s:%d: removed alias %s" % (argv[2], line, name))
        if found:
            return 1
        print("OK: no removed alias in %s" % argv[2])
        return 0
    print(__doc__.strip().splitlines()[2], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
