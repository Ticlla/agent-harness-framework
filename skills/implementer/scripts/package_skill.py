#!/usr/bin/env python3
"""package_skill.py - lint a skill, then zip it for distribution (e.g. upload to claude.ai).

Usage:
    python3 package_skill.py <skill-dir> [--out DIR]      (default DIR: ./dist)

Runs `harness_lint.py skill` first and refuses to package on any error. The zip is
<out>/<skill-name>.zip with the skill folder at its root. Left out: __pycache__/,
*.pyc, .DS_Store, and the installer's .ahf-installed marker.

Exit codes: 0 = packaged; 1 = lint errors (nothing written); 2 = usage error.
Stdlib only, Python 3.8+. Windows: use `python` or `py -3`.
"""

import argparse
import sys
import zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_DIR.parent / "designer" / "scripts"))
import harness_lint as hl  # noqa: E402

SKIP_DIRS = {"__pycache__", ".git"}
SKIP_FILES = {".DS_Store", ".ahf-installed"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def included(rel):
    return (not any(part in SKIP_DIRS for part in rel.parts) and rel.name not in SKIP_FILES
            and rel.suffix not in SKIP_SUFFIXES)


def main(argv=None):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="package_skill.py")
    parser.add_argument("skill_dir", type=Path)
    parser.add_argument("--out", type=Path, default=Path("dist"))
    args = parser.parse_args(argv)

    skill = args.skill_dir.resolve()
    if not skill.is_dir():
        print("package_skill.py: not a directory: %s" % args.skill_dir, file=sys.stderr)
        return 2
    findings = hl.lint_skill(skill)
    if hl.emit(str(args.skill_dir), findings):
        print("Not packaged: fix the errors above.", file=sys.stderr)
        return 1

    target = (args.out / ("%s.zip" % skill.name)).resolve()
    files = sorted(p for p in skill.rglob("*")
                   if p.is_file() and p.resolve() != target and included(p.relative_to(skill)))
    args.out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(str(target), "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            zf.write(str(path), (Path(skill.name) / path.relative_to(skill)).as_posix())
    print("packaged %d file(s) -> %s" % (len(files), args.out / ("%s.zip" % skill.name)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
