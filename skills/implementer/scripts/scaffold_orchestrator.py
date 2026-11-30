#!/usr/bin/env python3
"""scaffold_orchestrator.py - the mechanical part of the implementer, as one command.

Builds or resyncs <home>/<orchestrator>/ from a canonical HARNESS_DESIGN.md:

  generated (always rewritten from the design / implementer assets):
    references/HARNESS_DESIGN.md   banner + exact copy of the design
    assets/workflow.mermaid.md     every §14 subsection that holds a mermaid block
    scripts/plan.py, revert_item.py, scope_lock.py   from implementer assets/scripts/
                                   (batch harnesses; scope_lock.py also when §7 uses it)
  created once, then hand-written (never overwritten):
    SKILL.md                       from assets/orchestrator-SKILL.template.md with the
                                   name, description, batch flow, §7 gates and §2 bootstrap
                                   filled in; the remaining {PLACEHOLDERS} are the model's job
    references/skill-delegation.md §6 delegate table (resolved path, when, input contract)
    references/harness-spec.md     stub with a placeholder for the condensed spec
  resynced in an existing SKILL.md:
    the batch flow under "## Workflow diagrams" (kept identical to §14)

The script refuses designs that fail `harness_lint.py design` and rules-only designs
(see references/rules-only.md). After it runs, fill the placeholders it lists, then run
`harness_lint.py orchestrator <dir> --design <design>` until it exits 0.

Usage:
    python3 scaffold_orchestrator.py --design harness-designs/<name>/HARNESS_DESIGN.md --home <home>

Exit codes: 0 = scaffolded/resynced; 1 = design refused; 2 = usage error.
Stdlib only, Python 3.8+. Windows: use `python` or `py -3`.
"""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]                     # .../implementer
ASSETS = SKILL_DIR / "assets"
# designer and implementer are siblings in a clone, an install dir and the plugin alike.
sys.path.insert(0, str(SKILL_DIR.parent / "designer" / "scripts"))
import harness_lint as hl  # noqa: E402

BANNER = "<!-- GENERATED COPY — do not edit. Canonical: %s -->\n"
RUNTIME_SCRIPTS = ("plan.py", "revert_item.py", "scope_lock.py")


def section(text, number):
    return hl.split_numbered(hl.COMMENT.sub("", text)).get(number, "")


def workflow_markdown(name, design_rel, design_text):
    """§14 → assets/workflow.mermaid.md: '### X' subsections with a mermaid block become '## X'."""
    body = section(design_text, 14)
    chunks = re.split(r"^### ", body, flags=re.M)[1:]
    kept = ["## " + chunk.rstrip("\n") + "\n" for chunk in chunks if "```mermaid" in chunk]
    head = "# Workflow diagrams — %s\n\n> Generated copy of design §14 (canonical: `%s`).\n" % (name, design_rel)
    return head + "\n" + "\n".join(kept)


def delegate_rows(design_text):
    """§6 delegate table rows as dicts (skill, location, when, contract)."""
    s6 = section(design_text, 6)
    subs = hl.subsections(s6)
    body = next((b for t, b in subs.items() if t.startswith("delegate skills")), s6)
    rows, header = [], None
    for cells in hl.table_rows(body):
        if header is None:
            if hl.strip_md(cells[0]).lower() == "skill":
                header = [hl.strip_md(c).lower() for c in cells]
            continue
        if not hl.strip_md(cells[0]):
            continue
        get = lambda label: next((cells[i] for i, h in enumerate(header) if h.startswith(label) and i < len(cells)), "")
        rows.append({"skill": hl.strip_md(cells[0]), "location": get("location"),
                     "when": get("when"), "contract": get("input")})
    return rows


def yaml_scalar(value):
    """Quote a frontmatter scalar when unquoted YAML would reject it (e.g. ': ', ' #', leading indicator)."""
    if (": " in value or value.endswith(":") or " #" in value
            or (value and value[0] in "\"'[{&*!|>%@`")):
        return json.dumps(value, ensure_ascii=False)
    return value


def fill_skill_template(template, name, design_text, facts):
    row13 = hl.row_lookup(section(design_text, 13))
    row2 = hl.row_lookup(section(design_text, 2))
    s7 = section(design_text, 7)
    s7_blocks = hl.fences(s7, "bash") or hl.fences(s7)
    gates = "\n".join(b.rstrip("\n") for b in s7_blocks)
    index_line = row13("AGENTS.md index line")
    values = {
        "{ORCHESTRATOR_NAME}": name,
        "{ORCHESTRATOR_TITLE}": name.replace("-", " "),
        "{FROM_SECTION_13_AGENTS_INDEX_LINE}": yaml_scalar(index_line) if index_line else "{FROM_SECTION_13_AGENTS_INDEX_LINE}",
        "{EMBED_BATCH_FLOWCHART_FROM_SECTION_14}": (facts["batch_flow"] or "").rstrip("\n")
                                                   or "{EMBED_BATCH_FLOWCHART_FROM_SECTION_14}",
        "{COPY_FROM_HARNESS_DESIGN_SECTION_7}": gates or "{COPY_FROM_HARNESS_DESIGN_SECTION_7}",
        "{WORKTREE_BOOTSTRAP_FROM_SECTION_2}": row2("Worktree bootstrap") or "{WORKTREE_BOOTSTRAP_FROM_SECTION_2}",
    }
    for key, value in values.items():
        template = template.replace(key, value)
    return template


def resync_batch_flow(skill_text, batch_flow):
    """Replace the first mermaid block under '## Workflow diagrams' with §14's batch flow."""
    m = re.search(r"^## Workflow diagrams[^\n]*\n(.*?)(?=^## |\Z)", skill_text, re.M | re.S)
    if not m or batch_flow is None:
        return skill_text
    section_text = m.group(1)
    new_section, n = re.subn(r"(```mermaid[ \t]*\n).*?(^[ \t]*```)", lambda b: b.group(1) + batch_flow + b.group(2),
                             section_text, count=1, flags=re.M | re.S)
    if not n:
        return skill_text
    return skill_text[:m.start(1)] + new_section + skill_text[m.end(1):]


def write_lf(path, content):
    """Write with LF line endings on every OS (Path.write_text has no newline= before 3.10)."""
    with open(str(path), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


class Writer:
    def __init__(self, root):
        self.root, self.log = root, []

    def write(self, rel, content, overwrite=True):
        path = self.root / rel
        if path.exists():
            old = path.read_text(encoding="utf-8")
            if not overwrite:
                self.log.append(("kept", rel))
                return
            if old == content:
                self.log.append(("unchanged", rel))
                return
            status = "updated"
        else:
            status = "created"
        path.parent.mkdir(parents=True, exist_ok=True)
        write_lf(path, content)
        self.log.append((status, rel))


def main(argv=None):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="scaffold_orchestrator.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--design", required=True, type=Path, help="canonical harness-designs/<name>/HARNESS_DESIGN.md")
    parser.add_argument("--home", required=True, type=Path, help="§13 orchestrator home, e.g. skills or examples/skills")
    args = parser.parse_args(argv)

    if not args.design.is_file():
        print("scaffold_orchestrator.py: design not found: %s" % args.design, file=sys.stderr)
        return 2
    design_text = hl.read(args.design)

    findings = hl.lint_design(args.design)
    errors = [x for x in findings if x[0] == "ERROR"]
    if errors:
        for _, code, msg in errors:
            print("design: ERROR %s: %s" % (code, msg), file=sys.stderr)
        print("Refused: fix the design (designer / enhancer) until `harness_lint.py design` exits 0.", file=sys.stderr)
        return 1
    row13 = hl.row_lookup(section(design_text, 13))
    if (row13("Implementation mode") or "").lower() == "rules-only":
        print("Refused: §13 mode is rules-only — follow references/rules-only.md; there is no orchestrator skill.",
              file=sys.stderr)
        return 1
    name = row13("New orchestrator skill name")
    facts = hl.design_facts(args.design)
    batch = (hl.row_lookup(section(design_text, 2))("Batch shape") or "").lower() == "batch"
    try:
        design_rel = args.design.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        design_rel = "harness-designs/%s/HARNESS_DESIGN.md" % name

    out = Writer(args.home / name)
    out.write("references/HARNESS_DESIGN.md", (BANNER % design_rel) + design_text)
    out.write("assets/workflow.mermaid.md", workflow_markdown(name, design_rel, design_text))

    wanted = list(RUNTIME_SCRIPTS) if batch else (["scope_lock.py"] if "scope_lock.py" in section(design_text, 7) else [])
    for script in wanted:
        out.write("scripts/" + script, (ASSETS / "scripts" / script).read_text(encoding="utf-8"))

    skill_md = out.root / "SKILL.md"
    if skill_md.exists():
        old = skill_md.read_text(encoding="utf-8")
        new = resync_batch_flow(old, facts["batch_flow"])
        if new != old:
            write_lf(skill_md, new)
            out.log.append(("updated", "SKILL.md (batch flow resynced from §14)"))
        else:
            out.log.append(("kept", "SKILL.md"))
    else:
        template = (ASSETS / "orchestrator-SKILL.template.md").read_text(encoding="utf-8")
        out.write("SKILL.md", fill_skill_template(template, name, design_text, facts))

    rows = delegate_rows(design_text)
    table = ["# Skill delegation — %s" % name, "",
             "| Delegate | Resolved path (§6) | When | Input contract |",
             "|----------|--------------------|------|----------------|"]
    table += ["| `%s` | %s | %s | %s |" % (r["skill"], r["location"], r["when"], r["contract"]) for r in rows]
    table += ["", "Load each delegate by name; never copy its procedure into this skill."]
    out.write("references/skill-delegation.md", "\n".join(table) + "\n", overwrite=False)
    out.write("references/harness-spec.md",
              "# Harness spec — %s (condensed)\n\nFull design: `references/HARNESS_DESIGN.md`.\n\n"
              "{CONDENSE_SECTIONS_3_TO_9_OF_THE_DESIGN — done means, worklist, state, per-item loop, gates, "
              "human checkpoints}\n" % name, overwrite=False)

    for status, rel in out.log:
        print("  %-9s %s" % (status, rel))

    left = [x for x in hl.lint_orchestrator(out.root, args.design) if x[0] == "ERROR"]
    if left:
        print("\nTo do before `harness_lint.py orchestrator` passes (%d):" % len(left))
        for _, code, msg in left:
            print("  %s: %s" % (code, msg))
    else:
        print("\nharness_lint.py orchestrator: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
