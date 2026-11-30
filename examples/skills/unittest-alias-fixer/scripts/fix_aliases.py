#!/usr/bin/env python3
"""fix_aliases.py - replace unittest aliases removed in Python 3.12, in one file.

Usage: python3 fix_aliases.py <test-file>

Exit 0 = done (or nothing to do); 3 = the file uses an alias with no safe replacement,
file left unchanged (reasons on stderr); 2 = usage error. Stdlib only, Python 3.8+.
"""

import re
import sys
from pathlib import Path

MAPPING = {
    "assertEquals": "assertEqual",
    "failUnlessEqual": "assertEqual",
    "assertNotEquals": "assertNotEqual",
    "failIfEqual": "assertNotEqual",
    "assertAlmostEquals": "assertAlmostEqual",
    "failUnlessAlmostEqual": "assertAlmostEqual",
    "assertNotAlmostEquals": "assertNotAlmostEqual",
    "failIfAlmostEqual": "assertNotAlmostEqual",
    "assert_": "assertTrue",
    "failUnless": "assertTrue",
    "failIf": "assertFalse",
    "failUnlessRaises": "assertRaises",
    "assertRegexpMatches": "assertRegex",
    "assertNotRegexpMatches": "assertNotRegex",
    "assertRaisesRegexp": "assertRaisesRegex",
}
NO_SAFE_REPLACEMENT = {"assertDictContainsSubset"}

CALL = re.compile(r"\bself\.(%s)\(" % "|".join(sorted(MAPPING, key=len, reverse=True)))
UNSAFE = re.compile(r"\bself\.(%s)\(" % "|".join(NO_SAFE_REPLACEMENT))


def main(argv):
    # UTF-8 I/O everywhere: on Windows a piped stdin/stdout defaults to the ANSI code page, so
    # non-ASCII text (§, —, file names) would reach UTF-8 readers (agents, tests) as invalid bytes.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    path = Path(argv[1])
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as exc:
        print("fix_aliases.py: %s" % exc, file=sys.stderr)
        return 2

    unsafe = [(source.count("\n", 0, m.start()) + 1, m.group(1)) for m in UNSAFE.finditer(source)]
    if unsafe:
        for line, name in unsafe:
            print("%s:%d: %s has no safe replacement — needs a human decision" % (path, line, name),
                  file=sys.stderr)
        return 3

    converted, n = CALL.subn(lambda m: "self.%s(" % MAPPING[m.group(1)], source)
    if n:
        path.write_text(converted, encoding="utf-8")
    print("%s: %d alias(es) replaced" % (path, n))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
