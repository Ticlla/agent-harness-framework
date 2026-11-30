#!/usr/bin/env python3
"""harness_lint.py - machine-check a HARNESS_DESIGN.md.

The framework's own rule (§7): a deterministic check must be a command that
exits non-zero on failure, never a checklist item for the model to "verify".
This script is that command for the deterministic parts of the designer ->
implementer handoff. Judgment items (fidelity, wording, whether the design is
any good) stay in references/design-implementer-handoff.md.

Usage:
    python3 harness_lint.py design <HARNESS_DESIGN.md> [<HARNESS_DESIGN.md> ...]

Windows: use `python` or `py -3`. Stdlib only, Python 3.8+.

Exit codes: 0 = no errors (warnings may be printed), 1 = at least one error,
2 = usage error or unreadable file.

Checks (each finding carries its code):
    E-SECTIONS          a numbered section §1-§14 is missing
    E-S13-FIELD         a required §13 row is missing/empty, or the mode is not
                        exactly "orchestrator skill" or "rules-only"
    E-NAME              orchestrator name is not kebab-case, or differs from the
                        folder that holds HARNESS_DESIGN.md
    E-S14-MERMAID       orchestrator-skill mode with fewer than 2 mermaid blocks
                        in §14
    E-DELEGATE-DIAGRAM  a §6 delegate is missing from the §14 skill-bundle or
                        delegation-graph diagram
    E-S6-SIBLING        a §6 delegate location is a sibling-repo path (../...);
                        resolution is install-dir-authoritative
    E-PLACEHOLDER       unfilled template placeholders such as {TASK_SUMMARY}
    E-S7-NO-GATE        orchestrator-skill mode with no code block in §7
    E-PRINT-GATE        a §7 gate only prints its verdict
                        (`... && echo BLOCK || echo OK` exits 0 either way)
    W-PROMPT-ENG        §13 lacks the "Prompt engineering:" self-report line
                        (advisory, as in designer step 6a)
"""

import re
import sys
from pathlib import Path

REQUIRED_SECTIONS = range(1, 15)

# §13 rows the implementer parses (see implementer/references/parse-section-13.md),
# matched by case-insensitive prefix of the row label.
S13_ROWS = [
    "Implementation mode",
    "New orchestrator skill name",
    "Orchestrator home",
    "Orchestrator owns",
    "Delegate skills",
    "New skills needed",
    "assets/",
    "AGENTS.md index line",
]

MODES = {"orchestrator skill": "orchestrator", "rules-only": "rules-only"}

KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
COMMENT = re.compile(r"<!--.*?-->", re.S)
SECTION = re.compile(r"^##\s+(\d+)\.[^\n]*$", re.M)
SUBSECTION = re.compile(r"^###\s+([^\n]*)$", re.M)
FENCE = re.compile(r"^[ \t]*```[ \t]*([\w-]*)[^\n]*\n(.*?)^[ \t]*```[ \t]*$", re.M | re.S)
# Template placeholders: {ALL_CAPS} tokens and the two lowercase ones the
# templates use. `${VAR}` in shell code is not a placeholder.
PLACEHOLDER = re.compile(r"(?<!\$)(\{[A-Z][A-Z0-9_]{2,}\}|\{proposed-skill-name\}|\{orchestrator\})")
PRINT_ONLY = re.compile(r"&&\s*(?:echo|printf)\b[^|&;]*\|\|\s*(?:echo|printf)\b")
SIBLING = re.compile(r"(?:^|[\s`(])\.\./")


def strip_md(cell):
    """Table cell -> plain value: drop backticks, bold markers and spaces."""
    return cell.replace("`", "").replace("**", "").strip()


def split_sections(text):
    """{section number: body text up to the next '## ' heading}."""
    sections = {}
    heads = list(SECTION.finditer(text))
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        sections[int(m.group(1))] = text[m.end():end]
    return sections


def table_rows(body):
    """Rows of every markdown table in body, as lists of cells (separator rows dropped)."""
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


def subsections(body):
    """{subsection title (lowercase): body} for '### ' headings."""
    out = {}
    heads = list(SUBSECTION.finditer(body))
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(body)
        out[m.group(1).strip().lower()] = body[m.end():end]
    return out


def mermaid_blocks(body):
    return [m.group(2) for m in FENCE.finditer(body) if m.group(1).lower() == "mermaid"]


def lint_design(path):
    """Return a list of (level, code, message) findings for one design file."""
    findings = []

    def err(code, msg):
        findings.append(("ERROR", code, msg))

    def warn(code, msg):
        findings.append(("WARN", code, msg))

    text = COMMENT.sub("", path.read_text(encoding="utf-8").replace("\r\n", "\n"))
    sections = split_sections(text)

    missing = [n for n in REQUIRED_SECTIONS if n not in sections]
    if missing:
        err("E-SECTIONS", "missing section(s): " + ", ".join("§%d" % n for n in missing))

    # --- §13 -------------------------------------------------------------
    s13 = sections.get(13, "")
    rows = {}
    for cells in table_rows(s13):
        if len(cells) >= 2:
            rows[strip_md(cells[0])] = strip_md(cells[1])

    def row(label):
        for key, value in rows.items():
            if key.lower().startswith(label.lower()):
                return value
        return None

    for label in S13_ROWS:
        value = row(label)
        if not value:
            err("E-S13-FIELD", "§13 row '%s' is %s" % (label, "missing" if value is None else "empty"))

    mode = MODES.get((row("Implementation mode") or "").lower())
    if row("Implementation mode") and mode is None:
        err("E-S13-FIELD", "§13 Implementation mode must be exactly 'orchestrator skill' or "
                           "'rules-only', got '%s'" % row("Implementation mode"))

    name = row("New orchestrator skill name")
    if name:
        if not KEBAB.match(name):
            err("E-NAME", "orchestrator name '%s' is not kebab-case" % name)
        elif path.name == "HARNESS_DESIGN.md" and path.parent.name != name:
            err("E-NAME", "orchestrator name '%s' does not match its folder '%s'"
                % (name, path.parent.name))

    if "Prompt engineering:" not in s13:
        warn("W-PROMPT-ENG", "§13 has no 'Prompt engineering:' self-report line (designer step 6a)")

    # --- §6 delegates ----------------------------------------------------
    delegates = []
    header_seen = False
    for cells in table_rows(sections.get(6, "")):
        if strip_md(cells[0]).lower() == "skill":
            header_seen = True
            continue
        if header_seen and strip_md(cells[0]):
            delegates.append(strip_md(cells[0]))
            location = cells[2] if len(cells) > 2 else ""
            if SIBLING.search(location):
                err("E-S6-SIBLING", "§6 delegate '%s' location '%s' is a sibling-repo path; record "
                    "the install-dir path (e.g. ~/.claude/skills/%s)"
                    % (delegates[-1], strip_md(location), delegates[-1]))

    # --- §14 diagrams ----------------------------------------------------
    s14 = sections.get(14, "")
    if mode == "orchestrator":
        if len(mermaid_blocks(s14)) < 2:
            err("E-S14-MERMAID", "§14 needs at least 2 mermaid blocks (skill bundle + batch flow), "
                "found %d" % len(mermaid_blocks(s14)))
        subs = subsections(s14)
        for title in ("skill bundle", "delegation graph"):
            body = next((b for t, b in subs.items() if t.startswith(title)), None)
            diagram = "\n".join(mermaid_blocks(body)) if body is not None else ""
            for d in delegates:
                if not re.search(r"(?<![\w-])" + re.escape(d) + r"(?![\w-])", diagram):
                    err("E-DELEGATE-DIAGRAM", "§6 delegate '%s' is missing from the §14 %s diagram"
                        % (d, title))

    # --- §7 gates --------------------------------------------------------
    s7_blocks = [m.group(2) for m in FENCE.finditer(sections.get(7, ""))]
    if mode == "orchestrator" and not s7_blocks:
        err("E-S7-NO-GATE", "§7 has no code block: deterministic gates must be executable commands")
    for block in s7_blocks:
        for line in block.splitlines():
            if not line.lstrip().startswith("#") and PRINT_ONLY.search(line):
                err("E-PRINT-GATE", "§7 gate only prints its verdict (exits 0 either way): "
                    + line.strip())

    # --- placeholders ----------------------------------------------------
    tokens = sorted(set(PLACEHOLDER.findall(text)))
    if tokens:
        err("E-PLACEHOLDER", "unfilled template placeholder(s): " + ", ".join(tokens))

    return findings


def main(argv):
    if len(argv) < 3 or argv[1] != "design":
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    errors = 0
    for arg in argv[2:]:
        path = Path(arg)
        try:
            findings = lint_design(path)
        except OSError as exc:
            print("%s: cannot read: %s" % (arg, exc), file=sys.stderr)
            return 2
        for level, code, msg in findings:
            print("%s: %s %s: %s" % (arg, level, code, msg))
        n_err = sum(1 for f in findings if f[0] == "ERROR")
        n_warn = len(findings) - n_err
        errors += n_err
        print("%s: %s (%d error(s), %d warning(s))" % (arg, "FAIL" if n_err else "OK", n_err, n_warn))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
