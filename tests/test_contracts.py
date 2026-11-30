"""Contract-drift tests for the framework's own docs.

The meta-skills are prose that other agents follow; a rule restated in several files drifts
(one commit once updated 4 copies of the delegate-resolution rule and left 7 stale). Rules now
live in single-source contracts under skills/designer/references/; these tests catch the
known ways the copies rot:

- phrases from superseded rules reappearing,
- relative markdown links that no longer resolve,
- paths listed in a SKILL.md "Resources" table that do not exist,
- the example orchestrator's copies of the implementer's scripts drifting from the originals,
- the catalog drifting from the shape harness-design-layout.md defines.

Run: python3 -m unittest tests.test_contracts -v     (stdlib only)
"""

import re
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Maintained prose. Vendored skills keep their upstream text; the review note is historical.
EXCLUDE = ("skills/prompt-engineering/", "docs/codex_feedback_")


def maintained(*suffixes):
    """Git-tracked files only: untracked local tool folders are not the repo's prose."""
    out = subprocess.run(["git", "ls-files", "-z"], cwd=str(REPO), capture_output=True, check=True).stdout
    for rel in sorted(p.decode("utf-8") for p in out.split(b"\0") if p):
        path = REPO / rel
        if path.is_file() and path.suffix in suffixes and not any(rel.startswith(e) for e in EXCLUDE):
            yield rel, path


# Each phrase belongs to a rule that was replaced; the comment names the replacement.
STALE = {
    r"co-located": "delegates resolve from runtime roots (delegate-resolution.md)",
    r"Prefer `git status --porcelain`": "scope lock = diff vs <base> + untracked (gate-rules.md §4)",
    r"HARNESS_CHECKLIST": "never existed; expiry lives in the design's §10",
    r"\bjet-|fusion-worktree|harness-study/|check_grounding|Gate 6": "instance names leaked into meta-skills",
    r"§1 domain|batch-processing": "two-item smoke keys off §2 Batch shape",
    r"Cursor lever|Cursor-oriented lever": "runtime-neutral 'Runtime lever'",
    r"pointer only|catalog pointer|Root pointer": "there is no repo-root HARNESS_DESIGN.md pointer",
    r"install-dir-authoritative|install-dir path": "resolution roots (delegate-resolution.md)",
    r"Five-skill pipeline": "four meta-skills + the orchestrator",
    r"<short>": "worktree path placeholder is <wt>",
    r"quick_validate|init_skill|(?<!/)skills/skill-creator|skill-creator/(?:scripts|dist)":
        "skill-creator is no longer vendored: harness_lint.py skill, scaffold_orchestrator.py, package_skill.py",
    r"\.\./designer/scripts/harness_lint\.py": "use <designer skill>/scripts/harness_lint.py (shell cwd is repo root)",
    r"&& echo \"?BLOCK[^|\n]*\|\| echo": "print-only gate (gate-rules.md §1) — only allowed when quoted as the anti-pattern",
}
# Files that quote an anti-pattern on purpose, to name it.
ALLOWED = {
    r"quick_validate|init_skill|(?<!/)skills/skill-creator|skill-creator/(?:scripts|dist)": {
        "skills/designer/scripts/harness_lint.py",   # names the check it replaced
        "tests/test_harness_lint.py",
    },
    r"&& echo \"?BLOCK[^|\n]*\|\| echo": {"skills/designer/references/gate-rules.md",
                                           "skills/designer/assets/HARNESS_DESIGN.template.md",
                                           "skills/designer/SKILL.md",
                                           "skills/validator/references/preflight-checklist.md",
                                           "skills/designer/scripts/harness_lint.py",
                                           "tests/test_harness_lint.py"},
}


class ContractDriftTest(unittest.TestCase):

    def test_no_superseded_phrases(self):
        problems = []
        for rel, path in maintained(".md", ".html", ".py", ".sh", ".ps1", ".yml"):
            if rel == "tests/test_contracts.py":
                continue
            text = path.read_text(encoding="utf-8")
            for pattern, why in STALE.items():
                if rel in ALLOWED.get(pattern, ()):
                    continue
                for m in re.finditer(pattern, text):
                    line = text.count("\n", 0, m.start()) + 1
                    problems.append("%s:%d: %r — %s" % (rel, line, m.group(0), why))
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_relative_markdown_links_resolve(self):
        broken = []
        for rel, path in maintained(".md"):
            text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
            for target in re.findall(r"\]\(([^)\s#]+)(?:#[^)]*)?\)", text):
                if re.match(r"^[a-z]+:", target):
                    continue
                if not (path.parent / target).exists():
                    broken.append("%s -> %s" % (rel, target))
        self.assertEqual(broken, [], "\n" + "\n".join(broken))

    def test_skill_resources_tables_point_at_real_files(self):
        missing = []
        for skill_md in sorted(REPO.glob("skills/*/SKILL.md")) + sorted(REPO.glob("examples/skills/*/SKILL.md")):
            rel_skill = skill_md.parent.relative_to(REPO).as_posix() + "/"
            if any(rel_skill.startswith(e) for e in EXCLUDE):
                continue
            text = skill_md.read_text(encoding="utf-8")
            if "## Resources" not in text:
                continue
            section = text.split("## Resources", 1)[1].split("\n## ", 1)[0]
            for cell in re.findall(r"^\|\s*`([^`]+)`", section, re.M):
                if any(ch in cell for ch in "<{*"):
                    continue
                if not (skill_md.parent / cell).exists():
                    missing.append("%s: %s" % (skill_md.relative_to(REPO), cell))
        self.assertEqual(missing, [], "\n" + "\n".join(missing))

    def test_example_scripts_match_implementer_assets(self):
        assets = REPO / "skills" / "implementer" / "assets" / "scripts"
        copies = REPO / "examples" / "skills" / "unittest-alias-harness" / "scripts"
        for script in sorted(assets.glob("*.py")):
            self.assertEqual((copies / script.name).read_bytes(), script.read_bytes(),
                             "examples copy of %s drifted from the implementer asset" % script.name)
        impl_md = (REPO / "skills" / "implementer" / "SKILL.md").read_text(encoding="utf-8")
        res_section = impl_md.split("## Resources", 1)[1].split("\n## ", 1)[0]
        for script in sorted(assets.glob("*.py")):
            self.assertIn("assets/scripts/" + script.name, res_section,
                          "implementer/SKILL.md Resources does not list assets/scripts/%s" % script.name)

    def test_catalog_matches_layout_and_designs(self):
        layout = (REPO / "skills" / "designer" / "references" / "harness-design-layout.md").read_text(encoding="utf-8")
        catalog = (REPO / "harness-designs" / "README.md").read_text(encoding="utf-8")
        header = next(l for l in layout.splitlines() if l.startswith("| Orchestrator |"))
        self.assertIn(header, catalog, "catalog header differs from harness-design-layout.md")
        rows = [l for l in catalog.splitlines() if l.startswith("| ") and not l.startswith(("| Orchestrator", "|--"))]
        names = {r.split("|")[1].strip() for r in rows}
        for row in rows:
            cells = [c.strip() for c in row.strip("|").split("|")]
            self.assertEqual(len(cells), 5, row)
            self.assertIn(cells[4], ("designed", "built", "validated", "stale"), row)
            self.assertTrue((REPO / cells[2]).is_file(), "catalog points at a missing design: " + cells[2])
        for design in REPO.glob("harness-designs/*/HARNESS_DESIGN.md"):
            self.assertIn(design.parent.name, names, "design without a catalog row: " + design.parent.name)


if __name__ == "__main__":
    unittest.main()
