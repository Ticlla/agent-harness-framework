"""Tests for the implementer's own scripts: scaffold_orchestrator.py and package_skill.py.

The worked example is the reference: scaffolding its design must reproduce the committed
generated files byte for byte, keep the hand-written ones, and leave only judgment work
(placeholders, harness-specific gate scripts) for a fresh orchestrator.

Run: python3 -m unittest tests.test_implementer_scripts -v     (stdlib only, Python 3.8+)
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills" / "implementer" / "scripts"
SCAFFOLD = SCRIPTS / "scaffold_orchestrator.py"
PACKAGE = SCRIPTS / "package_skill.py"
LINT = REPO / "skills" / "designer" / "scripts" / "harness_lint.py"
DESIGN = REPO / "harness-designs" / "unittest-alias-harness" / "HARNESS_DESIGN.md"
EXAMPLE = REPO / "examples" / "skills" / "unittest-alias-harness"
GENERATED = ("references/HARNESS_DESIGN.md", "assets/workflow.mermaid.md",
             "scripts/plan.py", "scripts/revert_item.py", "scripts/scope_lock.py")
HAND_WRITTEN = ("SKILL.md", "references/skill-delegation.md", "references/harness-spec.md")


def run(script, *args, cwd=REPO):
    proc = subprocess.run([sys.executable, str(script), *map(str, args)], cwd=str(cwd),
                          capture_output=True, text=True, encoding="utf-8")
    return proc.returncode, proc.stdout + proc.stderr


class ScaffoldTest(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ahf-scaffold-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def scaffold(self, home):
        return run(SCAFFOLD, "--design", DESIGN, "--home", home)

    def test_regenerating_the_example_changes_nothing(self):
        home = self.tmp / "home"
        shutil.copytree(str(EXAMPLE), str(home / EXAMPLE.name))
        rc, out = self.scaffold(home)
        self.assertEqual(rc, 0, out)
        for rel in GENERATED + HAND_WRITTEN:
            self.assertEqual((home / EXAMPLE.name / rel).read_bytes(), (EXAMPLE / rel).read_bytes(), rel)
        self.assertIn("harness_lint.py orchestrator: OK", out)
        self.assertNotIn("updated", out)
        self.assertNotIn("created", out)

    def test_fresh_scaffold_leaves_only_judgment_work(self):
        rc, out = self.scaffold(self.tmp)
        self.assertEqual(rc, 0, out)
        skill = self.tmp / EXAMPLE.name
        for rel in GENERATED:
            self.assertEqual((skill / rel).read_bytes(), (EXAMPLE / rel).read_bytes(), rel)
        for rel in HAND_WRITTEN:
            self.assertTrue((skill / rel).is_file(), rel)
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: unittest-alias-harness", text)
        self.assertIn("Migrates every test file", text)                      # §13 AGENTS line
        self.assertIn("scripts/assert_parity.py <base> <item>", text)        # §7 gates
        rc, lint = run(LINT, "orchestrator", skill, "--design", DESIGN)
        self.assertEqual(rc, 1, lint)
        codes = {line.split()[2].rstrip(":") for line in lint.splitlines() if " ERROR " in line}
        self.assertEqual(codes, {"E-PLACEHOLDER", "E-ORCH-SCRIPT"}, lint)    # judgment work only
        self.assertIn("scripts/aliases.py", lint)                            # names the gate scripts to write

    def test_second_run_is_idempotent(self):
        self.scaffold(self.tmp)
        rc, out = self.scaffold(self.tmp)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("created", out)
        self.assertNotIn("updated", out)

    def test_resyncs_a_drifted_batch_flow_and_keeps_the_rest(self):
        home = self.tmp / "home"
        shutil.copytree(str(EXAMPLE), str(home / EXAMPLE.name))
        skill_md = home / EXAMPLE.name / "SKILL.md"
        original = skill_md.read_text(encoding="utf-8")
        drifted = original.replace("Pass -->|no| Revert[revert_item.py to base] --> Loop", "Pass -->|no| Work")
        self.assertNotEqual(drifted, original)
        skill_md.write_text(drifted, encoding="utf-8")
        rc, out = self.scaffold(home)
        self.assertEqual(rc, 0, out)
        self.assertIn("batch flow resynced", out)
        self.assertEqual(skill_md.read_text(encoding="utf-8"), original)

    def test_hand_edited_generated_copy_is_regenerated(self):
        home = self.tmp / "home"
        shutil.copytree(str(EXAMPLE), str(home / EXAMPLE.name))
        copy = home / EXAMPLE.name / "references" / "HARNESS_DESIGN.md"
        copy.write_text(copy.read_text(encoding="utf-8").replace("Max 2 attempts", "Max 9 attempts"), encoding="utf-8")
        rc, out = self.scaffold(home)
        self.assertEqual(rc, 0, out)
        self.assertEqual(copy.read_bytes(), (EXAMPLE / "references" / "HARNESS_DESIGN.md").read_bytes())

    def test_refuses_a_design_that_fails_lint(self):
        rc, out = run(SCAFFOLD, "--design", REPO / "skills" / "designer" / "assets" / "HARNESS_DESIGN.template.md",
                      "--home", self.tmp)
        self.assertEqual(rc, 1, out)
        self.assertIn("Refused", out)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def test_refuses_rules_only(self):
        design = self.tmp / "unittest-alias-harness" / "HARNESS_DESIGN.md"
        design.parent.mkdir()
        text = DESIGN.read_text(encoding="utf-8").replace("| Implementation mode | orchestrator skill |",
                                                           "| Implementation mode | rules-only |")
        design.write_text(text, encoding="utf-8")
        rc, out = run(SCAFFOLD, "--design", design, "--home", self.tmp / "home")
        self.assertEqual(rc, 1, out)
        self.assertIn("rules-only", out)
        self.assertFalse((self.tmp / "home").exists())

    def test_scaffold_quotes_yaml_unsafe_description_and_accepts_non_bash_fence(self):
        design = self.tmp / "unittest-alias-harness" / "HARNESS_DESIGN.md"
        design.parent.mkdir()
        text = DESIGN.read_text(encoding="utf-8")
        text = text.replace(
            "Migrates every test file still using unittest aliases removed in Python 3.12, one gated item at a time, blocking what has no safe replacement",
            "Migrates tests: one file at a time (Python 3.12)",
        )
        text = text.replace("## 7. Verification & completion gates\n\n```bash\n",
                            "## 7. Verification & completion gates\n\n```sh\n")
        design.write_text(text, encoding="utf-8")
        home = self.tmp / "home"
        rc, out = run(SCAFFOLD, "--design", design, "--home", home)
        self.assertEqual(rc, 0, out)
        skill = home / "unittest-alias-harness"
        rc_skill, out_skill = run(LINT, "skill", skill)
        self.assertEqual(rc_skill, 0, out_skill)
        skill_md = (skill / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('description: "Migrates tests: one file at a time (Python 3.12)"', skill_md)
        self.assertIn("scripts/assert_parity.py <base> <item>", skill_md)


class PackageTest(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ahf-package-"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)

    def test_packages_without_caches(self):
        skill = self.tmp / "unittest-alias-harness"
        shutil.copytree(str(EXAMPLE), str(skill))
        (skill / "scripts" / "__pycache__").mkdir(exist_ok=True)
        (skill / "scripts" / "__pycache__" / "plan.cpython-312.pyc").write_bytes(b"x")
        (skill / ".ahf-installed").write_text("", encoding="utf-8")
        rc, out = run(PACKAGE, skill, "--out", self.tmp / "dist")
        self.assertEqual(rc, 0, out)
        names = zipfile.ZipFile(str(self.tmp / "dist" / "unittest-alias-harness.zip")).namelist()
        self.assertIn("unittest-alias-harness/SKILL.md", names)
        self.assertFalse([n for n in names if "__pycache__" in n or n.endswith(".ahf-installed")], names)

    def test_refuses_a_skill_that_fails_lint(self):
        skill = self.tmp / "renamed-folder"
        shutil.copytree(str(EXAMPLE), str(skill))
        rc, out = run(PACKAGE, skill, "--out", self.tmp / "dist")
        self.assertEqual(rc, 1, out)
        self.assertIn("E-SKILL-NAME", out)
        self.assertFalse((self.tmp / "dist").exists())

    def test_package_out_inside_skill_dir_does_not_include_self(self):
        skill = self.tmp / "unittest-alias-harness"
        shutil.copytree(str(EXAMPLE), str(skill))
        out_dir = skill / "dist"
        rc1, out1 = run(PACKAGE, skill, "--out", out_dir)
        self.assertEqual(rc1, 0, out1)
        rc2, out2 = run(PACKAGE, skill, "--out", out_dir)
        self.assertEqual(rc2, 0, out2)
        names = zipfile.ZipFile(str(out_dir / "unittest-alias-harness.zip")).namelist()
        self.assertFalse([n for n in names if n.endswith(".zip")], names)


if __name__ == "__main__":
    unittest.main()
