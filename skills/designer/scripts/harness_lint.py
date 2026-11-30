#!/usr/bin/env python3
"""harness_lint.py - machine-check harness designs, orchestrators and validation reports.

The framework's own rule (gate-rules.md §1): a deterministic check must be a command
that exits non-zero on failure, never a checklist item for the model to "verify".
This script is that command for the deterministic parts of the designer -> implementer
-> validator handoffs. Judgment items stay in the checklists.

Usage:
    python3 harness_lint.py design <HARNESS_DESIGN.md> [...]
    python3 harness_lint.py orchestrator <orchestrator-dir> [--design <HARNESS_DESIGN.md>]
    python3 harness_lint.py report <VALIDATION_REPORT.md> [--design <HARNESS_DESIGN.md>]
    python3 harness_lint.py hash <HARNESS_DESIGN.md>     print the design's content hash

Windows: use `python` or `py -3`. Stdlib only, Python 3.8+.
Exit codes: 0 = no errors (warnings may be printed), 1 = errors, 2 = usage error / unreadable file.

design checks:
    E-SECTIONS          a numbered section §1-§14 is missing
    E-S2-FIELD          §2 lacks Target runtime / Worktree bootstrap, or Batch shape is not
                        exactly "batch" or "single"
    E-S13-FIELD         a required §13 row is missing/empty, or the mode is not exactly
                        "orchestrator skill" or "rules-only"
    E-NAME              orchestrator name is not kebab-case or differs from its folder
    E-S14-MERMAID       orchestrator mode with fewer than 2 mermaid blocks in §14
    E-DELEGATE-DIAGRAM  a §6 delegate is missing from the §14 skill-bundle or delegation graph
    E-S6-SIBLING        a §6 delegate location is a sibling-repo path (../...)
    E-PLACEHOLDER       unfilled template placeholders such as {TASK_SUMMARY}
    E-S7-NO-GATE        orchestrator mode with no code block in §7
    E-PRINT-GATE        a §7 gate only prints its verdict (`... && echo BLOCK || echo OK`)
    W-PROMPT-ENG        §13 lacks the "Prompt engineering:" self-report line (advisory)

orchestrator checks:
    E-ORCH-FILE         a required file is missing
    E-ORCH-NAME         SKILL.md frontmatter name differs from the folder, or no description
    E-ORCH-SECTION      SKILL.md lacks a required section of the orchestrator template
    E-ORCH-DRIFT        (--design) generated copy or embedded batch flow differs from the design
    E-ORCH-DELEGATE     (--design) a §6 delegate is not named in references/skill-delegation.md
    E-ORCH-SCRIPT       SKILL.md references scripts/<file> that does not exist
    E-PLACEHOLDER, E-PRINT-GATE   as above, in the skill's markdown

report checks:
    E-REPORT-FIELD      Status/Round/Mode/design hash missing or not a single allowed value
    E-REPORT-GATE       a gate row result is not exactly pass / fail / n-a
    E-REPORT-STATUS     Status contradicts the content (validated with a failed gate or an
                        unticked box or a failure signal; failed with no failure signal)
    E-REPORT-SIGNAL     failed report with a root cause / mode outside the enhancer enums
    E-REPORT-STALE      (--design) Status validated but the design hash no longer matches
    E-PLACEHOLDER       unfilled {...} placeholders
    W-PROMPT-AUDIT      no "Prompt audit:" line
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path

COMMENT = re.compile(r"<!--.*?-->", re.S)
SECTION = re.compile(r"^##\s+(\d+)\.[^\n]*$", re.M)
H2 = re.compile(r"^##\s+([^\n]*)$", re.M)
SUBSECTION = re.compile(r"^###\s+([^\n]*)$", re.M)
FENCE = re.compile(r"^[ \t]*```[ \t]*([\w-]*)[^\n]*\n(.*?)^[ \t]*```[ \t]*$", re.M | re.S)
# Template placeholders: {ALL_CAPS} tokens and the two lowercase ones the templates use.
# `${VAR}` in shell code is not a placeholder.
PLACEHOLDER = re.compile(r"(?<!\$)(\{[A-Z][A-Z0-9_]{2,}[^{}\n]*\}|\{proposed-skill-name\}|\{orchestrator\})")
REPORT_PLACEHOLDER = re.compile(r"(?<!\$)\{[^{}\n]+\}")
PRINT_ONLY = re.compile(r"&&\s*(?:echo|printf)\b[^|&;]*\|\|\s*(?:echo|printf)\b")
SIBLING = re.compile(r"(?:^|[\s`(])\.\./")
KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
BANNER = "<!-- GENERATED COPY"

S13_ROWS = ["Implementation mode", "New orchestrator skill name", "Orchestrator home", "Orchestrator owns",
            "Delegate skills", "New skills needed", "assets/", "AGENTS.md index line"]
MODES = {"orchestrator skill": "orchestrator", "rules-only": "rules-only"}
ORCH_SECTIONS = ["Preflight", "State & resume", "Per-item loop", "Retry policy", "Workflow diagrams",
                 "Verification gates", "Fail-closed rules"]
REPORT_STATUS = ("validated", "failed", "stale")
ROOT_CAUSES = ("failed handoff", "drift", "runtime mismatch")
ENHANCER_MODES = ("instance-only", "meta-only", "full-loop")
GATE_RESULTS = ("pass", "fail", "n-a")


class Findings(list):
    def err(self, code, msg):
        self.append(("ERROR", code, msg))

    def warn(self, code, msg):
        self.append(("WARN", code, msg))


# --- markdown helpers ------------------------------------------------------------

def read(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def strip_md(cell):
    return cell.replace("`", "").replace("**", "").strip()


def split_numbered(text):
    """{section number: body up to the next numbered '## N.' heading}."""
    heads = list(SECTION.finditer(text))
    return {int(m.group(1)): text[m.end():(heads[i + 1].start() if i + 1 < len(heads) else len(text))]
            for i, m in enumerate(heads)}


def split_h2(text):
    """{'## ' heading title: body}."""
    heads = list(H2.finditer(text))
    return {m.group(1).strip(): text[m.end():(heads[i + 1].start() if i + 1 < len(heads) else len(text))]
            for i, m in enumerate(heads)}


def subsections(body):
    heads = list(SUBSECTION.finditer(body))
    return {m.group(1).strip().lower(): body[m.end():(heads[i + 1].start() if i + 1 < len(heads) else len(body))]
            for i, m in enumerate(heads)}


def table_rows(body):
    rows = []
    for line in body.splitlines():
        line = line.strip()
        if not (line.startswith("|") and line.endswith("|")):
            continue
        cells = [c.strip() for c in line[1:-1].split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows


def row_lookup(body):
    rows = {strip_md(c[0]): strip_md(c[1]) for c in table_rows(body) if len(c) >= 2}

    def row(label):
        for key, value in rows.items():
            if key.lower().startswith(label.lower()):
                return value
        return None
    return row


def fences(body, lang=None):
    return [m.group(2) for m in FENCE.finditer(body) if lang is None or m.group(1).lower() == lang]


def without_banner(text):
    if text.startswith(BANNER):
        return text.split("\n", 1)[1] if "\n" in text else ""
    return text


def design_hash(path):
    """Content hash of a design; a generated copy (banner line) hashes like its canonical source."""
    return "sha256:" + hashlib.sha256(without_banner(read(path)).encode("utf-8")).hexdigest()[:12]


def norm_block(block):
    return "\n".join(line.rstrip() for line in block.strip().splitlines())


def has_word(word, text):
    return bool(re.search(r"(?<![\w-])" + re.escape(word) + r"(?![\w-])", text))


def strip_code(text):
    """Remove fenced and inline code spans so literal braces in commands do not look like placeholders."""
    return re.sub(r"`[^`\n]+`", "", FENCE.sub("", text))


def print_only_lines(text):
    out = []
    for block in fences(text):
        for line in block.splitlines():
            if not line.lstrip().startswith("#") and PRINT_ONLY.search(line):
                out.append(line.strip())
    return out


# --- design ----------------------------------------------------------------------

def design_facts(path):
    """Parsed pieces of a design that the orchestrator and report checks reuse."""
    text = COMMENT.sub("", without_banner(read(path)))
    sections = split_numbered(text)
    s6 = sections.get(6, "")
    s6_subs = subsections(s6)
    delegate_body = next((b for t, b in s6_subs.items() if t.startswith("delegate skills")), s6)
    delegates, locations = [], {}
    header_seen = False
    for line in delegate_body.splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            if header_seen:
                break
            continue
        cells = [c.strip() for c in s[1:-1].split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        if not header_seen:
            if strip_md(cells[0]).lower() == "skill":
                header_seen = True
            continue
        if strip_md(cells[0]):
            name = strip_md(cells[0])
            delegates.append(name)
            locations[name] = cells[2] if len(cells) > 2 else ""
    s14 = subsections(sections.get(14, ""))
    batch = next((b for t, b in s14.items() if t.startswith("orchestrator batch flow")), "")
    batch_blocks = fences(batch, "mermaid")
    return {"text": text, "sections": sections, "delegates": delegates, "locations": locations,
            "s14": s14, "batch_flow": batch_blocks[0] if batch_blocks else None}


def lint_design(path):
    f = Findings()
    facts = design_facts(path)
    text, sections = facts["text"], facts["sections"]

    missing = [n for n in range(1, 15) if n not in sections]
    if missing:
        f.err("E-SECTIONS", "missing section(s): " + ", ".join("§%d" % n for n in missing))

    s2 = row_lookup(sections.get(2, ""))
    for label in ("Target runtime", "Worktree bootstrap"):
        if not s2(label):
            f.err("E-S2-FIELD", "§2 row '%s' is %s" % (label, "missing" if s2(label) is None else "empty"))
    shape = (s2("Batch shape") or "").lower()
    if shape not in ("batch", "single"):
        f.err("E-S2-FIELD", "§2 Batch shape must be exactly 'batch' or 'single', got '%s'"
              % (s2("Batch shape") or "missing"))

    s13 = sections.get(13, "")
    row = row_lookup(s13)
    for label in S13_ROWS:
        if not row(label):
            f.err("E-S13-FIELD", "§13 row '%s' is %s" % (label, "missing" if row(label) is None else "empty"))
    mode = MODES.get((row("Implementation mode") or "").lower())
    if row("Implementation mode") and mode is None:
        f.err("E-S13-FIELD", "§13 Implementation mode must be exactly 'orchestrator skill' or 'rules-only', "
              "got '%s'" % row("Implementation mode"))
    name = row("New orchestrator skill name")
    if name:
        if not KEBAB.match(name):
            f.err("E-NAME", "orchestrator name '%s' is not kebab-case" % name)
        elif path.name == "HARNESS_DESIGN.md" and path.parent.name != name:
            f.err("E-NAME", "orchestrator name '%s' does not match its folder '%s'" % (name, path.parent.name))
    if "Prompt engineering:" not in s13:
        f.warn("W-PROMPT-ENG", "§13 has no 'Prompt engineering:' self-report line (designer step 6a)")

    for d in facts["delegates"]:
        if SIBLING.search(facts["locations"][d]):
            f.err("E-S6-SIBLING", "§6 delegate '%s' location '%s' is a sibling-repo path; record the resolved "
                  "path (e.g. ~/.claude/skills/%s)" % (d, strip_md(facts["locations"][d]), d))

    if mode == "orchestrator":
        n_mermaid = len(fences(sections.get(14, ""), "mermaid"))
        if n_mermaid < 2:
            f.err("E-S14-MERMAID", "§14 needs at least 2 mermaid blocks (skill bundle + batch flow), found %d"
                  % n_mermaid)
        for title in ("skill bundle", "delegation graph"):
            body = next((b for t, b in facts["s14"].items() if t.startswith(title)), None)
            diagram = "\n".join(fences(body, "mermaid")) if body is not None else ""
            for d in facts["delegates"]:
                if not has_word(d, diagram):
                    f.err("E-DELEGATE-DIAGRAM", "§6 delegate '%s' is missing from the §14 %s diagram" % (d, title))
        if not fences(sections.get(7, "")):
            f.err("E-S7-NO-GATE", "§7 has no code block: deterministic gates must be executable commands")
    for line in print_only_lines(sections.get(7, "")):
        f.err("E-PRINT-GATE", "§7 gate only prints its verdict (exits 0 either way): " + line)

    tokens = sorted(set(PLACEHOLDER.findall(text)))
    if tokens:
        f.err("E-PLACEHOLDER", "unfilled template placeholder(s): " + ", ".join(tokens))
    return f


# --- orchestrator ----------------------------------------------------------------

def lint_orchestrator(skill_dir, design=None):
    f = Findings()
    skill_md = skill_dir / "SKILL.md"
    required = ["SKILL.md", "assets/workflow.mermaid.md", "references/harness-spec.md",
                "references/skill-delegation.md", "references/HARNESS_DESIGN.md"]
    for rel in required:
        if not (skill_dir / rel).is_file():
            f.err("E-ORCH-FILE", "missing %s" % rel)
    if not skill_md.is_file():
        return f
    text = read(skill_md)

    front = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    name = re.search(r"^name:\s*(.+)$", front.group(1), re.M) if front else None
    desc = re.search(r"^description:\s*(.+)$", front.group(1), re.M) if front else None
    if not name or name.group(1).strip() != skill_dir.name:
        f.err("E-ORCH-NAME", "frontmatter name must equal the folder name '%s'" % skill_dir.name)
    if not desc or not desc.group(1).strip():
        f.err("E-ORCH-NAME", "frontmatter description is missing")

    h2 = split_h2(text)
    for title in ORCH_SECTIONS:
        if not any(t.lower().startswith(title.lower()) for t in h2):
            f.err("E-ORCH-SECTION", "SKILL.md has no '## %s' section" % title)

    # Own scripts only: bare `scripts/x` or `<skill>/scripts/x` — not another skill's scripts.
    own = re.compile(r"(?:(?<![\w/.~>-])|(?<=<skill>/))scripts/([\w.-]+\.(?:py|sh|ps1))")
    for rel in sorted(set(own.findall(text))):
        if not (skill_dir / "scripts" / rel).is_file():
            f.err("E-ORCH-SCRIPT", "SKILL.md references scripts/%s, which does not exist" % rel)

    mermaid_file = skill_dir / "assets" / "workflow.mermaid.md"
    if mermaid_file.is_file() and len(fences(read(mermaid_file), "mermaid")) < 2:
        f.err("E-ORCH-FILE", "assets/workflow.mermaid.md needs the §14 mermaid blocks (found < 2)")

    for md in sorted(skill_dir.rglob("*.md")):
        rel = md.relative_to(skill_dir).as_posix()
        body = COMMENT.sub("", without_banner(read(md)))
        tokens = sorted(set(PLACEHOLDER.findall(body)))
        if tokens:
            f.err("E-PLACEHOLDER", "%s: unfilled placeholder(s): %s" % (rel, ", ".join(tokens)))
    for line in print_only_lines(text):
        f.err("E-PRINT-GATE", "SKILL.md gate only prints its verdict: " + line)

    if design is not None:
        copy = skill_dir / "references" / "HARNESS_DESIGN.md"
        if copy.is_file():
            copy_text = read(copy)
            if not copy_text.startswith(BANNER):
                f.err("E-ORCH-DRIFT", "references/HARNESS_DESIGN.md lacks the GENERATED COPY banner line")
            if without_banner(copy_text) != read(design):
                f.err("E-ORCH-DRIFT", "references/HARNESS_DESIGN.md differs from the canonical design %s "
                      "(re-run the implementer; never hand-edit the copy)" % design)
        facts = design_facts(design)
        wf = h2.get(next((t for t in h2 if t.lower().startswith("workflow diagrams")), ""), "")
        embedded = fences(wf, "mermaid")
        if facts["batch_flow"] is not None and (not embedded or
                                                norm_block(embedded[0]) != norm_block(facts["batch_flow"])):
            f.err("E-ORCH-DRIFT", "the batch flow in SKILL.md '## Workflow diagrams' differs from design §14")
        delegation = skill_dir / "references" / "skill-delegation.md"
        if delegation.is_file():
            body = read(delegation)
            for d in facts["delegates"]:
                if not has_word(d, body):
                    f.err("E-ORCH-DELEGATE", "§6 delegate '%s' is not named in references/skill-delegation.md" % d)
    return f


# --- report ----------------------------------------------------------------------

def header(text, field):
    m = re.search(r"^>\s*%s:\s*(.+)$" % re.escape(field), text, re.M)
    return m.group(1).strip() if m else None


def bullet(body, field):
    m = re.search(r"^-\s*%s:\s*(.+)$" % re.escape(field), body, re.M)
    return m.group(1).strip() if m else None


def lint_report(path, design=None):
    f = Findings()
    text = COMMENT.sub("", read(path))

    status = header(text, "Status")
    if status not in REPORT_STATUS:
        f.err("E-REPORT-FIELD", "Status must be exactly one of %s, got '%s'" % ("/".join(REPORT_STATUS), status))
    round_ = header(text, "Round")
    if not round_ or not re.match(r"^\d+\b", round_):
        f.err("E-REPORT-FIELD", "Round must be a number, got '%s'" % round_)
    mode = header(text, "Mode")
    if mode not in MODES:
        f.err("E-REPORT-FIELD", "Mode must be 'orchestrator skill' or 'rules-only', got '%s'" % mode)
    version = header(text, "Design version validated") or ""
    pinned = re.search(r"sha256:[0-9a-f]{12}", version)
    if not pinned:
        f.err("E-REPORT-FIELD", "'Design version validated' must carry the design hash (harness_lint.py hash)")

    sections = split_h2(text)
    gates_body = next((b for t, b in sections.items() if t.lower().startswith("gate results")), "")
    results = []
    for cells in table_rows(gates_body)[1:]:
        result = strip_md(cells[-1]).lower()
        if result not in GATE_RESULTS:
            f.err("E-REPORT-GATE", "gate '%s' result must be exactly pass / fail / n-a, got '%s'"
                  % (strip_md(cells[0]), strip_md(cells[-1])))
        results.append(result)

    signal = next((b for t, b in sections.items() if t.lower().startswith("failure signal")), None)
    signoff = next((b for t, b in sections.items() if t.lower().startswith("human sign-off")), "")
    if status == "validated":
        if "fail" in results:
            f.err("E-REPORT-STATUS", "Status validated but a gate failed")
        if mode != "rules-only" and "pass" not in results:
            f.err("E-REPORT-STATUS", "Status validated requires at least one passing gate result")
        if re.search(r"^\s*-\s*\[ \]", text, re.M):
            f.err("E-REPORT-STATUS", "Status validated but a checkbox is unticked (preflight or sign-off)")
        if not re.search(r"^\s*-\s*\[[xX]\]", signoff, re.M):
            f.err("E-REPORT-STATUS", "Status validated requires a ticked checkbox in '## Human sign-off'")
        if signal is not None:
            f.err("E-REPORT-STATUS", "Status validated but the report has a Failure signal section (delete it)")
    if status == "failed":
        if signal is None:
            f.err("E-REPORT-STATUS", "Status failed but there is no Failure signal section for the enhancer")
        else:
            if bullet(signal, "Root cause") not in ROOT_CAUSES:
                f.err("E-REPORT-SIGNAL", "Root cause must be one of: " + " | ".join(ROOT_CAUSES))
            if bullet(signal, "Suggested mode") not in ENHANCER_MODES:
                f.err("E-REPORT-SIGNAL", "Suggested mode must be one of: " + " | ".join(ENHANCER_MODES))

    if "Prompt audit:" not in text:
        f.warn("W-PROMPT-AUDIT", "no 'Prompt audit:' line (write 'Prompt audit: n/a' when skipped)")
    tokens = sorted(set(REPORT_PLACEHOLDER.findall(strip_code(text))))
    if tokens:
        f.err("E-PLACEHOLDER", "unfilled placeholder(s): " + ", ".join(tokens[:8]) + (" …" if len(tokens) > 8 else ""))

    if design is not None and pinned and status == "validated":
        current = design_hash(design)
        if pinned.group(0) != current:
            f.err("E-REPORT-STALE", "report validated %s but the design is now %s — mark it stale and re-validate"
                  % (pinned.group(0), current))
    return f


# --- CLI -------------------------------------------------------------------------

def emit(label, findings):
    for level, code, msg in findings:
        print("%s: %s %s: %s" % (label, level, code, msg))
    n_err = sum(1 for x in findings if x[0] == "ERROR")
    print("%s: %s (%d error(s), %d warning(s))" % (label, "FAIL" if n_err else "OK", n_err, len(findings) - n_err))
    return n_err


def main(argv=None):
    # UTF-8 I/O everywhere: on Windows a piped stdin/stdout defaults to the ANSI code page, so
    # non-ASCII text (§, —, file names) would reach UTF-8 readers (agents, tests) as invalid bytes.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="harness_lint.py", description="Machine-check harness artifacts.")
    sub = parser.add_subparsers(dest="cmd")
    p = sub.add_parser("design")
    p.add_argument("paths", nargs="+", type=Path)
    p = sub.add_parser("orchestrator")
    p.add_argument("skill_dir", type=Path)
    p.add_argument("--design", type=Path)
    p = sub.add_parser("report")
    p.add_argument("path", type=Path)
    p.add_argument("--design", type=Path)
    p = sub.add_parser("hash")
    p.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_usage(sys.stderr)
        return 2

    try:
        if args.cmd == "hash":
            print(design_hash(args.path))
            return 0
        if args.cmd == "design":
            errors = sum(emit(str(p), lint_design(p)) for p in args.paths)
        elif args.cmd == "orchestrator":
            if not args.skill_dir.is_dir():
                print("%s: not a directory" % args.skill_dir, file=sys.stderr)
                return 2
            errors = emit(str(args.skill_dir), lint_orchestrator(args.skill_dir, args.design))
        else:
            errors = emit(str(args.path), lint_report(args.path, args.design))
    except OSError as exc:
        print("cannot read: %s" % exc, file=sys.stderr)
        return 2
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
