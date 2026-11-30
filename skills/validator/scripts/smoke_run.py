#!/usr/bin/env python3
"""smoke_run.py - run the orchestrator in a FRESH headless Claude Code session.

The validator must not smoke-run the orchestrator in its own context: that context
already holds the design, the gates and the expected outcome, so a pass proves less
than it seems, and it never shows whether the orchestrator loads by name at all.
This script starts an independent `claude -p` session inside the throwaway worktree
with only a natural user request, records the full transcript, and reports what the
session actually did.

Usage:
    python3 smoke_run.py --wt <worktree> --skill <orchestrator-name> --request "<user request>"
                         [--delegate <name> ...] [--model sonnet] [--timeout 1800]
                         [--transcript PATH] [--claude CMD]

Defaults: transcript at <wt>.transcript.jsonl (next to the worktree, outside its git
tree, matched by the preflight sweep glob /tmp/hv-<orchestrator>-*); model from the
user's settings unless --model is given.

The session may read, edit and run commands (it must, to do the work) but can never
push: `git push` and `gh` are denied. It runs with --no-session-persistence and
--strict-mcp-config (no MCP servers).

The request must scope the run by count ("only the first 2 items of the plan"), never by
naming items: named files read as per-file work and route to the delegate. Pass each §6
delegate with --delegate: a session that loads a delegate BEFORE the orchestrator used it
directly, bypassing the plan, the gates and the commits, and fails. Nobody answers a
headless session, so the request also carries the operator's pre-authorizations (see
references/smoke-run-worktree.md); a session that still stops to ask and leaves the
worktree untouched (no commit, no change) fails with "Work done: none".

Exit codes:
    0  the session finished, loaded the orchestrator by name before any delegate, and
       changed the worktree (a commit or a working-tree change)
    1  it did not load the orchestrator (trigger failure), loaded a delegate first (bypass),
       did no work, ended with an error, or timed out
    2  usage error, worktree missing, or the claude CLI is not available
Stdlib only, Python 3.8+. Needs Claude Code (`claude`) on PATH: in other runtimes the
validator falls back to an in-session run and records that in the report.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ALLOWED = "Bash Read Edit Write Glob Grep Skill Agent TodoWrite"
DENIED = "Bash(git push:*) Bash(gh:*) WebFetch WebSearch"


def loaded(event_tool, name):
    """True if a tool_use loads skill `name`: Skill(<name> or <plugin>:<name>) or Read(.../<name>/SKILL.md)."""
    tool, data = event_tool.get("name", ""), event_tool.get("input") or {}
    if tool == "Skill":
        skill = str(data.get("skill", ""))
        return skill == name or skill.endswith(":" + name)
    if tool == "Read":
        path = str(data.get("file_path", "")).replace("\\", "/")
        return path.endswith("/%s/SKILL.md" % name)
    return False


def git(wt, *args):
    """Output of a git command in wt, or None when wt is not a git work tree / git fails."""
    try:
        proc = subprocess.run(["git", "-C", str(wt)] + list(args), stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL)
    except OSError:
        return None
    return proc.stdout.decode("utf-8", "replace") if proc.returncode == 0 else None


def work_done(wt, head_before):
    """(commits, changed paths) since head_before, or None when wt is not a git work tree."""
    if head_before is None:
        return None
    commits = git(wt, "rev-list", "--count", "%s..HEAD" % head_before)
    status = git(wt, "status", "--porcelain", "--untracked-files=all")
    if commits is None or status is None:
        return None
    return int(commits.strip() or 0), len([l for l in status.splitlines() if l.strip()])


def summarize(transcript_lines, name, delegates=()):
    """Parse stream-json lines into a summary dict."""
    tools, skills, result, hit, bypass = {}, [], None, False, None
    for line in transcript_lines:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "assistant":
            for item in (event.get("message") or {}).get("content") or []:
                if item.get("type") != "tool_use":
                    continue
                tools[item.get("name", "?")] = tools.get(item.get("name", "?"), 0) + 1
                if item.get("name") == "Skill":
                    skills.append(str((item.get("input") or {}).get("skill", "")))
                if not hit and bypass is None:
                    bypass = next((d for d in delegates if loaded(item, d)), None)
                hit = hit or loaded(item, name)
        elif event.get("type") == "result":
            result = event
    return {
        "orchestrator_loaded": hit,
        "delegate_first": bypass,
        "skills_loaded": skills,
        "tool_calls": tools,
        "finished": result is not None,
        "is_error": bool(result.get("is_error")) if result else True,
        "num_turns": result.get("num_turns") if result else None,
        "cost_usd": result.get("total_cost_usd") if result else None,
        "final_message": str(result.get("result", ""))[:600] if result else "",
    }


def main(argv=None):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="smoke_run.py")
    parser.add_argument("--wt", required=True, type=Path, help="throwaway worktree (cwd of the session)")
    parser.add_argument("--skill", required=True, help="orchestrator skill name that must be loaded")
    parser.add_argument("--request", required=True, help="natural user request, e.g. the §13 trigger phrase")
    parser.add_argument("--delegate", action="append", default=[],
                        help="§6 delegate skill name; loading it before the orchestrator fails (repeatable)")
    parser.add_argument("--model", default=None)
    parser.add_argument("--timeout", type=int, default=1800, help="seconds (default 1800)")
    parser.add_argument("--transcript", type=Path, default=None)
    parser.add_argument("--claude", default="claude", help="claude CLI command (tests pass a fake)")
    args = parser.parse_args(argv)

    if not args.wt.is_dir():
        print("smoke_run.py: worktree not found: %s" % args.wt, file=sys.stderr)
        return 2
    claude = shutil.which(args.claude) or (args.claude if Path(args.claude).is_file() else None)
    if not claude:
        print("smoke_run.py: '%s' not found — no Claude Code CLI; run the smoke in-session and record "
              "'Session: in-session' in the report" % args.claude, file=sys.stderr)
        return 2
    transcript = args.transcript or Path(str(args.wt.resolve()) + ".transcript.jsonl")

    cmd = [claude, "-p", args.request, "--output-format", "stream-json", "--verbose",
           "--permission-mode", "acceptEdits", "--allowedTools", ALLOWED, "--disallowedTools", DENIED,
           "--no-session-persistence", "--strict-mcp-config"]
    if args.model:
        cmd += ["--model", args.model]
    if claude.endswith(".py"):
        cmd = [sys.executable] + cmd
    # Allow a nested `claude -p` when the validator itself runs inside Claude Code.
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}

    head = git(args.wt, "rev-parse", "HEAD")
    head_before = head.strip() if head else None
    timed_out = False
    with open(str(transcript), "w", encoding="utf-8") as out:
        try:
            proc = subprocess.run(cmd, cwd=str(args.wt), env=env, stdout=out, stderr=subprocess.PIPE,
                                  timeout=args.timeout)
            exit_code, stderr = proc.returncode, proc.stderr.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            timed_out, exit_code, stderr = True, None, ""

    lines = transcript.read_text(encoding="utf-8").splitlines()
    s = summarize(lines, args.skill, args.delegate)
    work = work_done(args.wt, head_before)
    print("Session: independent (claude -p%s), cwd %s" % (", model %s" % args.model if args.model else "", args.wt))
    print("Transcript: %s" % transcript)
    if s["delegate_first"]:
        print("Orchestrator loaded by name: NO — delegate %s loaded first (harness bypassed)" % s["delegate_first"])
    else:
        print("Orchestrator loaded by name: %s" % ("yes" if s["orchestrator_loaded"] else "NO"))
    print("Skills loaded: %s" % (", ".join(s["skills_loaded"]) or "none"))
    print("Tool calls: %s" % (", ".join("%s×%d" % kv for kv in sorted(s["tool_calls"].items())) or "none"))
    print("Turns: %s · cost (est.): %s" % (s["num_turns"], "$%.2f" % s["cost_usd"] if s["cost_usd"] else "n/a"))
    if work is None:
        print("Work done: n/a (not a git worktree)")
    elif work == (0, 0):
        print("Work done: none — no commit and no change in the worktree (did the session stop to ask?)")
    else:
        print("Work done: %d commit(s), %d uncommitted path(s)" % work)
    if timed_out:
        print("Ended: TIMEOUT after %ss" % args.timeout)
    elif not s["finished"] or s["is_error"]:
        print("Ended: ERROR (exit %s) %s" % (exit_code, stderr.strip()[:300]))
    else:
        print("Ended: ok")
    if s["final_message"]:
        print("Final message: %s" % s["final_message"])

    ok = (s["orchestrator_loaded"] and not s["delegate_first"] and s["finished"] and not s["is_error"]
          and not timed_out and work != (0, 0))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
