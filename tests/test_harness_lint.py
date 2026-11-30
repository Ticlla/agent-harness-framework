"""Tests for skills/designer/scripts/harness_lint.py.

Each test copies the valid fixture design into a temp folder named after its
orchestrator, breaks one thing, and checks the linter fails with the expected
code (or passes, for the warning-only and rules-only cases).

Run: python3 -m unittest discover -s tests -v   (stdlib only, Python 3.8+)
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LINT = REPO / "skills" / "designer" / "scripts" / "harness_lint.py"
FIXTURE = REPO / "tests" / "fixtures" / "designs" / "demo-migration-harness" / "HARNESS_DESIGN.md"
TEMPLATE = REPO / "skills" / "designer" / "assets" / "HARNESS_DESIGN.template.md"
NAME = "demo-migration-harness"
BASE = FIXTURE.read_text(encoding="utf-8")


def run_lint(path):
    proc = subprocess.run([sys.executable, str(LINT), "design", str(path)],
                          capture_output=True, text=True, encoding="utf-8")
    return proc.returncode, proc.stdout + proc.stderr


class HarnessLintTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def lint_variant(self, text, folder=NAME):
        path = Path(self.tmp.name) / folder / "HARNESS_DESIGN.md"
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
        return run_lint(path)

    def replace(self, old, new, count=1):
        self.assertIn(old, BASE, "fixture no longer contains the text this test edits")
        return BASE.replace(old, new, count)

    def assert_fails_with(self, result, code):
        rc, out = result
        self.assertEqual(rc, 1, out)
        self.assertIn("ERROR " + code, out)

    # --- passing cases ----------------------------------------------------

    def test_valid_fixture_passes(self):
        rc, out = run_lint(FIXTURE)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("ERROR", out)
        self.assertNotIn("WARN", out)

    def test_crlf_line_endings_pass(self):
        self.assertEqual(self.lint_variant(BASE.replace("\n", "\r\n"))[0], 0)

    def test_missing_prompt_engineering_line_only_warns(self):
        rc, out = self.lint_variant(self.replace("Prompt engineering: guide consulted", "guide consulted"))
        self.assertEqual(rc, 0, out)
        self.assertIn("WARN W-PROMPT-ENG", out)

    def test_rules_only_needs_no_mermaid_or_gate_block(self):
        text = self.replace("| Implementation mode | orchestrator skill |", "| Implementation mode | rules-only |")
        text = text.split("## 14.")[0] + "## 14. Workflow diagrams (Mermaid)\n\nNone (rules-only).\n"
        self.assertEqual(self.lint_variant(text)[0], 0)

    def test_shell_variable_is_not_a_placeholder(self):
        text = self.replace('echo "OK: scope lock"', 'echo "OK: ${SCOPE_NAME}"')
        self.assertEqual(self.lint_variant(text)[0], 0)

    # --- failing cases ----------------------------------------------------

    def test_unfilled_template_fails(self):
        rc, out = run_lint(TEMPLATE)
        self.assertEqual(rc, 1, out)
        for code in ("E-PLACEHOLDER", "E-S13-FIELD", "E-NAME"):
            self.assertIn("ERROR " + code, out)

    def test_missing_section_14(self):
        self.assert_fails_with(self.lint_variant(BASE.split("## 14.")[0]), "E-SECTIONS")

    def test_missing_s13_row(self):
        self.assert_fails_with(self.lint_variant(self.replace("| assets/ templates | `PLAN.template.md` |\n", "")),
                               "E-S13-FIELD")

    def test_unchosen_mode(self):
        self.assert_fails_with(self.lint_variant(self.replace(
            "| Implementation mode | orchestrator skill |",
            "| Implementation mode | orchestrator skill / rules-only |")), "E-S13-FIELD")

    def test_name_not_kebab_case(self):
        self.assert_fails_with(self.lint_variant(
            BASE.replace("`demo-migration-harness`", "`Demo_Migration`"), folder="Demo_Migration"), "E-NAME")

    def test_name_differs_from_folder(self):
        self.assert_fails_with(self.lint_variant(BASE, folder="other-harness"), "E-NAME")

    def test_one_mermaid_block_only(self):
        text = BASE.split("### Orchestrator batch flow")[0]
        self.assert_fails_with(self.lint_variant(text), "E-S14-MERMAID")

    def test_delegate_missing_from_delegation_graph(self):
        text = self.replace("  ORCH[demo-migration-harness]\n  ORCH --> D1[jest-to-vitest]",
                            "  ORCH[demo-migration-harness]")
        self.assert_fails_with(self.lint_variant(text), "E-DELEGATE-DIAGRAM")

    def test_delegate_name_must_match_whole_word(self):
        # "jest-to-vitest-v2" in the diagram must not count as "jest-to-vitest".
        text = BASE.replace("OR --> D1[jest-to-vitest]", "OR --> D1[jest-to-vitest-v2]")
        self.assert_fails_with(self.lint_variant(text), "E-DELEGATE-DIAGRAM")

    def test_sibling_repo_delegate_path(self):
        self.assert_fails_with(self.lint_variant(self.replace(
            "`~/.claude/skills/jest-to-vitest`", "`../agent-skills/skills/jest-to-vitest`")), "E-S6-SIBLING")

    def test_leftover_placeholder(self):
        self.assert_fails_with(self.lint_variant(self.replace("## 5. Context strategy\n",
                                                              "## 5. Context strategy\n\n{TASK_SUMMARY}\n")),
                               "E-PLACEHOLDER")

    def test_print_only_gate(self):
        gate = ("git status --porcelain | cut -c4- | grep -vE '^(tests/|fixtures/)' | grep -q . "
                "&& echo \"BLOCK: out-of-scope changes\" || echo \"OK\"")
        self.assert_fails_with(self.lint_variant(self.replace("npx vitest run <spec-path>\n",
                                                              "npx vitest run <spec-path>\n" + gate + "\n")),
                               "E-PRINT-GATE")

    def test_no_gate_block_in_s7(self):
        start = BASE.index("## 7.")
        end = BASE.index("## 8.")
        text = BASE[:start] + "## 7. Verification & completion gates\n\nRun the tests.\n\n" + BASE[end:]
        self.assert_fails_with(self.lint_variant(text), "E-S7-NO-GATE")

    def test_usage_error_exits_2(self):
        proc = subprocess.run([sys.executable, str(LINT)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
