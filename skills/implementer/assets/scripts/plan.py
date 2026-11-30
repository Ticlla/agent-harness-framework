#!/usr/bin/env python3
"""plan.py - PLAN.md state for a batch orchestrator (copied into every orchestrator's scripts/).

PLAN.md is the only progress record of a run: a new session, or one after context
compaction, resumes from it. Every transition goes through this script, so the state
machine and the retry bound hold no matter what the model remembers.

Usage:
    python3 plan.py [--plan PATH] init ITEM [ITEM ...]   add items as todo (idempotent; "-" reads stdin)
    python3 plan.py [--plan PATH] next                   print first in-progress, else first todo
    python3 plan.py [--plan PATH] start ITEM [--max-attempts N]
                                                         mark in-progress and count the attempt
    python3 plan.py [--plan PATH] set ITEM STATUS [--reason TEXT]
                                                         (`set ITEM todo` resets attempts to 0)
    python3 plan.py [--plan PATH] note ITEM TEXT
    python3 plan.py [--plan PATH] summary
    python3 plan.py [--plan PATH] check                  fail while an item is in-progress
    python3 plan.py [--plan PATH] stop-guard             Claude Code Stop hook (payload on stdin)

STATUS: todo | in-progress | done | skipped | blocked.   --plan defaults to ./PLAN.md.

Exit codes:
    0  ok
    1  `next`: nothing left to do (the loop ends)
    2  `start`: attempts spent, item is now blocked  |  `check`/`stop-guard`: an item is in-progress
    3  usage error, unknown item, or malformed PLAN.md

Stdlib only, Python 3.8+. Windows: use `python` or `py -3`.
"""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

STATUSES = ("todo", "in-progress", "done", "skipped", "blocked")
HEADER = "| Item | Status | Attempts | Note |"
SEPARATOR = "|------|--------|----------|------|"


class PlanError(Exception):
    pass


def clean(text):
    """Table-safe cell text."""
    return " ".join(str(text).replace("|", "/").split())


def load(path):
    """Ordered list of rows: [item, status, attempts:int, note]."""
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return []
    rows = []
    in_table = False
    for raw in text.splitlines():
        line = raw.strip()
        if line == HEADER:
            in_table = True
            continue
        if not in_table or not line.startswith("|") or line == SEPARATOR:
            continue
        cells = [c.strip() for c in line[1:-1].split("|")]
        if len(cells) != 4 or cells[1] not in STATUSES or not cells[2].isdigit():
            raise PlanError("malformed PLAN.md row: %s" % raw)
        rows.append([cells[0].strip("`"), cells[1], int(cells[2]), cells[3]])
    if not in_table:
        raise PlanError("malformed PLAN.md: missing table header")
    return rows


def save(path, rows):
    counts = {s: sum(1 for r in rows if r[1] == s) for s in STATUSES}
    lines = [
        "# PLAN",
        "",
        "Managed by plan.py — edit statuses with `plan.py set`, not by hand.",
        "",
        "Progress: %d/%d done · %d blocked · %d skipped · %d in-progress · %d todo" % (
            counts["done"], len(rows), counts["blocked"], counts["skipped"],
            counts["in-progress"], counts["todo"]),
        "",
        HEADER,
        SEPARATOR,
    ]
    lines += ["| `%s` | %s | %d | %s |" % (r[0], r[1], r[2], clean(r[3])) for r in rows]
    parent = path.parent.resolve()
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(parent), prefix=".plan-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")
        os.replace(tmp, str(path))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def find(rows, item):
    for r in rows:
        if r[0] == item:
            return r
    raise PlanError("unknown item: %s (run `init` first)" % item)


def main(argv=None):
    # UTF-8 I/O everywhere: on Windows a piped stdin/stdout defaults to the ANSI code page, so
    # non-ASCII text (§, —, file names) would reach UTF-8 readers (agents, tests) as invalid bytes.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="plan.py", description="PLAN.md state for a batch orchestrator")
    parser.add_argument("--plan", default="PLAN.md", help="path to PLAN.md (default: ./PLAN.md)")
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("init")
    p.add_argument("items", nargs="+")
    sub.add_parser("next")
    p = sub.add_parser("start")
    p.add_argument("item")
    p.add_argument("--max-attempts", type=int, default=2)
    p = sub.add_parser("set")
    p.add_argument("item")
    p.add_argument("status", choices=STATUSES)
    p.add_argument("--reason", default=None)
    p = sub.add_parser("note")
    p.add_argument("item")
    p.add_argument("text")
    sub.add_parser("summary")
    sub.add_parser("check")
    sub.add_parser("stop-guard")
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_help(sys.stderr)
        return 3

    path = Path(args.plan)
    try:
        rows = load(path)

        if args.cmd == "init":
            items = args.items
            if items == ["-"]:
                items = [line.strip() for line in sys.stdin if line.strip()]
            known = {r[0] for r in rows}
            for item in items:
                if any(ch in item for ch in ("|", "`", "\n", "\r")):
                    raise PlanError("item contains forbidden character: %s" % item)
                if item not in known:
                    rows.append([item, "todo", 0, ""])
                    known.add(item)
            save(path, rows)
            print("%d item(s) in plan" % len(rows))
            return 0

        if args.cmd == "next":
            for wanted in ("in-progress", "todo"):
                for r in rows:
                    if r[1] == wanted:
                        print(r[0])
                        return 0
            return 1

        if args.cmd == "start":
            r = find(rows, args.item)
            if r[1] in ("done", "skipped", "blocked"):
                raise PlanError("item is %s; `set %s todo` to rework it" % (r[1], r[0]))
            if r[2] >= args.max_attempts:
                r[1] = "blocked"
                r[3] = "attempts exhausted (%d); last: %s" % (r[2], r[3] or "n/a")
                save(path, rows)
                print("blocked: %s" % r[0], file=sys.stderr)
                return 2
            r[1] = "in-progress"
            r[2] += 1
            save(path, rows)
            print(r[2])
            return 0

        if args.cmd == "set":
            r = find(rows, args.item)
            r[1] = args.status
            if args.status == "todo":
                r[2] = 0
            if args.reason is not None:
                r[3] = args.reason
            if args.status == "blocked" and not r[3]:
                raise PlanError("blocked needs --reason")
            save(path, rows)
            return 0

        if args.cmd == "note":
            find(rows, args.item)[3] = args.text
            save(path, rows)
            return 0

        if args.cmd == "summary":
            for s in STATUSES:
                print("%-12s %d" % (s, sum(1 for r in rows if r[1] == s)))
            for r in rows:
                if r[1] == "blocked":
                    print("blocked: %s — %s" % (r[0], r[3]))
            return 0

        in_progress = [r[0] for r in rows if r[1] == "in-progress"]

        if args.cmd == "check":
            if in_progress:
                print("in-progress: " + ", ".join(in_progress), file=sys.stderr)
                return 2
            return 0

        if args.cmd == "stop-guard":
            try:
                payload = json.loads(sys.stdin.read() or "{}")
            except ValueError:
                payload = {}
            if payload.get("stop_hook_active"):
                return 0  # already continued once because of this hook: never loop
            if in_progress:
                print("PLAN.md still has in-progress item(s): %s. Finish them (gates pass -> "
                      "`plan.py set <item> done`) or mark them blocked with a reason before stopping."
                      % ", ".join(in_progress), file=sys.stderr)
                return 2
            return 0

    except (PlanError, OSError) as exc:
        print("plan.py: %s" % exc, file=sys.stderr)
        return 3
    return 3


if __name__ == "__main__":
    sys.exit(main())
