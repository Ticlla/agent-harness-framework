"""Tests for skills/designer/scripts/harness_lint.py.

Each test copies the valid fixture design into a temp folder named after its
orchestrator, breaks one thing, and checks the linter fails with the expected
code (or passes, for the warning-only and rules-only cases).

Run: python3 -m unittest discover -s tests -v   (stdlib only, Python 3.8+)
"""

import os
import shutil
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


def run_lint(path, *extra, cmd="design"):
    proc = subprocess.run([sys.executable, str(LINT), cmd, str(path), *map(str, extra)],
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

    def test_output_is_utf8_even_when_the_pipe_defaults_to_ansi(self):
        # Windows pipes default to the ANSI code page (cp1252): '§' would arrive as byte 0xA7.
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        proc = subprocess.run([sys.executable, str(LINT), "design", str(TEMPLATE)], capture_output=True, env=env)
        self.assertIn("§", proc.stdout.decode("utf-8"))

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

    def test_unchosen_batch_shape(self):
        self.assert_fails_with(self.lint_variant(self.replace("| Batch shape | batch |", "| Batch shape | batch / single |")),
                               "E-S2-FIELD")

    def test_missing_target_runtime(self):
        self.assert_fails_with(self.lint_variant(self.replace("| Target runtime | Claude Code |\n", "")), "E-S2-FIELD")

    def test_second_table_in_s6_is_not_parsed_as_delegates(self):
        extra_table = ("\n### Avoid\n\n| Tool | Why |\n|------|-----|\n| `sed` | bulk rewrite |\n")
        text = self.replace("\n### Avoid\n", extra_table)
        rc, out = self.lint_variant(text)
        self.assertEqual(rc, 0, out)

    def test_usage_error_exits_2(self):
        proc = subprocess.run([sys.executable, str(LINT)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)


EXAMPLE_DESIGN = REPO / "harness-designs" / "unittest-alias-harness" / "HARNESS_DESIGN.md"
EXAMPLE_ORCH = REPO / "examples" / "skills" / "unittest-alias-harness"
REPORT_TEMPLATE = REPO / "skills" / "validator" / "assets" / "VALIDATION_REPORT.template.md"


class OrchestratorLintTest(unittest.TestCase):
    """`harness_lint.py orchestrator` against copies of the worked example's orchestrator."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def copy(self, folder="unittest-alias-harness"):
        dst = Path(self.tmp.name) / folder
        shutil.copytree(str(EXAMPLE_ORCH), str(dst))
        return dst

    def lint(self, skill_dir):
        return run_lint(skill_dir, "--design", EXAMPLE_DESIGN, cmd="orchestrator")

    def edit(self, path, old, new):
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def assert_fails_with(self, result, code):
        rc, out = result
        self.assertEqual(rc, 1, out)
        self.assertIn("ERROR " + code, out)

    def test_example_passes(self):
        rc, out = self.lint(EXAMPLE_ORCH)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("WARN", out)

    def test_example_design_passes(self):
        rc, out = run_lint(EXAMPLE_DESIGN)
        self.assertEqual(rc, 0, out)

    def test_missing_required_section(self):
        d = self.copy()
        self.edit(d / "SKILL.md", "## Retry policy", "## Retries")
        self.assert_fails_with(self.lint(d), "E-ORCH-SECTION")

    def test_name_differs_from_folder(self):
        self.assert_fails_with(self.lint(self.copy("other-harness")), "E-ORCH-NAME")

    def test_hand_edited_generated_copy(self):
        d = self.copy()
        self.edit(d / "references" / "HARNESS_DESIGN.md", "Max 2 attempts", "Max 5 attempts")
        self.assert_fails_with(self.lint(d), "E-ORCH-DRIFT")

    def test_generated_copy_without_banner(self):
        d = self.copy()
        copy = d / "references" / "HARNESS_DESIGN.md"
        copy.write_text(copy.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
        self.assert_fails_with(self.lint(d), "E-ORCH-DRIFT")

    def test_embedded_batch_flow_drift(self):
        d = self.copy()
        self.edit(d / "SKILL.md", "Pass -->|no| Revert[revert_item.py to base] --> Loop", "Pass -->|no| Work")
        self.assert_fails_with(self.lint(d), "E-ORCH-DRIFT")

    def test_delegate_missing_from_skill_delegation(self):
        d = self.copy()
        path = d / "references" / "skill-delegation.md"
        path.write_text(path.read_text(encoding="utf-8").replace("unittest-alias-fixer", "the fixer"), encoding="utf-8")
        self.assert_fails_with(self.lint(d), "E-ORCH-DELEGATE")

    def test_delegate_in_skill_delegation_must_match_whole_word(self):
        d = self.copy()
        path = d / "references" / "skill-delegation.md"
        path.write_text(path.read_text(encoding="utf-8").replace("unittest-alias-fixer", "unittest-alias-fixer-v2"),
                        encoding="utf-8")
        self.assert_fails_with(self.lint(d), "E-ORCH-DELEGATE")

    def test_referenced_script_missing(self):
        d = self.copy()
        (d / "scripts" / "assert_parity.py").unlink()
        self.assert_fails_with(self.lint(d), "E-ORCH-SCRIPT")

    def test_leftover_placeholder(self):
        d = self.copy()
        self.edit(d / "SKILL.md", "## Retry policy", "## Retry policy\n\n{MAX_ATTEMPTS} attempts.")
        self.assert_fails_with(self.lint(d), "E-PLACEHOLDER")

    def test_print_only_gate(self):
        d = self.copy()
        self.edit(d / "SKILL.md", "python3 <skill>/scripts/aliases.py check <item>",
                  "grep -q assertEquals <item> && echo BLOCK || echo OK")
        self.assert_fails_with(self.lint(d), "E-PRINT-GATE")

    def test_quoted_name_and_dot_dir_pass_orchestrator_lint(self):
        d = self.copy()
        self.edit(d / "SKILL.md", "name: unittest-alias-harness", 'name: "unittest-alias-harness"')
        proc = subprocess.run([sys.executable, str(LINT), "orchestrator", ".", "--design", str(EXAMPLE_DESIGN)],
                              cwd=str(d), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class ReportLintTest(unittest.TestCase):
    """`harness_lint.py report` and `hash`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.design = Path(self.tmp.name) / "unittest-alias-harness" / "HARNESS_DESIGN.md"
        self.design.parent.mkdir()
        self.design.write_text(EXAMPLE_DESIGN.read_text(encoding="utf-8"), encoding="utf-8")
        self.hash = subprocess.run([sys.executable, str(LINT), "hash", str(self.design)],
                                   capture_output=True, text=True).stdout.strip()

    def report(self, status="validated", gate="pass", box="x", extra="",
               session="independent (claude -p, model sonnet) via smoke_run.py", loaded="yes"):
        return "\n".join([
            "# VALIDATION_REPORT — unittest-alias-harness",
            "",
            "> Validated: 2026-11-30",
            "> Orchestrator: unittest-alias-harness",
            "> Design: harness-designs/unittest-alias-harness/HARNESS_DESIGN.md",
            "> Design version validated: Version 1 @ " + self.hash,
            "> Round: 1",
            "> Status: " + status,
            "> Mode: orchestrator skill",
            "> Scope: two items — batch-boundary smoke. Full-batch behavior NOT exercised.",
            "",
            "## Preflight (light, fail-fast)",
            "",
            "- [%s] 0b harness_lint design + orchestrator exit 0" % box,
            "",
            "## Smoke-run",
            "",
            "- Session: " + session,
            "- Orchestrator loaded by name: " + loaded,
            "",
            "## Gate results (§7)",
            "",
            "| Gate | Command | Result |",
            "|------|---------|--------|",
            "| run | python3 -m unittest tests.test_calc | %s |" % gate,
            "| fidelity-parity (migration only) | assert_parity.py | n-a |",
            "",
            "## Prompt audit",
            "",
            "Prompt audit: n/a — skipped",
            "",
            "Trigger eval: n/a — skill-creator not installed",
            "",
            "## Human sign-off (§8)",
            "",
            "- [%s] Operator: gates passed + output looks correct — Ada, 2026-11-30" % box,
            extra,
        ])

    def lint(self, text):
        path = Path(self.tmp.name) / "VALIDATION_REPORT.md"
        path.write_text(text, encoding="utf-8")
        return run_lint(path, "--design", self.design, cmd="report")

    def assert_fails_with(self, result, code):
        rc, out = result
        self.assertEqual(rc, 1, out)
        self.assertIn("ERROR " + code, out)

    def test_valid_report_passes(self):
        rc, out = self.lint(self.report())
        self.assertEqual(rc, 0, out)

    def test_validated_but_orchestrator_never_loaded_fails(self):
        self.assert_fails_with(self.lint(self.report(loaded="no")), "E-REPORT-STATUS")

    def test_in_session_smoke_run_only_warns(self):
        rc, out = self.lint(self.report(session="in-session (no Claude Code CLI)", loaded="n-a (in-session)"))
        self.assertEqual(rc, 0, out)
        self.assertIn("WARN W-SMOKE-SESSION", out)

    def test_missing_session_line_warns(self):
        rc, out = self.lint(self.report().replace("- Session: independent (claude -p, model sonnet) via smoke_run.py\n", ""))
        self.assertEqual(rc, 0, out)
        self.assertIn("WARN W-SMOKE-SESSION", out)

    def test_hash_ignores_generated_banner(self):
        copy = EXAMPLE_ORCH / "references" / "HARNESS_DESIGN.md"
        got = subprocess.run([sys.executable, str(LINT), "hash", str(copy)], capture_output=True, text=True).stdout.strip()
        self.assertEqual(got, self.hash)
        self.assertRegex(self.hash, r"^sha256:[0-9a-f]{12}$")

    def test_design_edit_makes_validated_report_stale(self):
        self.design.write_text(self.design.read_text(encoding="utf-8") + "\nchanged\n", encoding="utf-8")
        self.assert_fails_with(self.lint(self.report()), "E-REPORT-STALE")

    def test_validated_with_failed_gate(self):
        self.assert_fails_with(self.lint(self.report(gate="fail")), "E-REPORT-STATUS")

    def test_validated_with_unticked_signoff(self):
        self.assert_fails_with(self.lint(self.report(box=" ")), "E-REPORT-STATUS")

    def test_validated_without_signoff_section_fails(self):
        text = self.report().split("## Human sign-off")[0]
        self.assert_fails_with(self.lint(text), "E-REPORT-STATUS")

    def test_validated_with_all_na_gates_fails(self):
        self.assert_fails_with(self.lint(self.report(gate="n-a")), "E-REPORT-STATUS")

    def test_report_braces_in_inline_code_are_not_placeholders(self):
        text = self.report().replace("python3 -m unittest tests.test_calc", "`awk '{print $1}' tests/test_calc.py`")
        rc, out = self.lint(text)
        self.assertEqual(rc, 0, out)

    def test_unchosen_gate_result(self):
        self.assert_fails_with(self.lint(self.report(gate="pass / fail")), "E-REPORT-GATE")

    def test_failed_without_failure_signal(self):
        self.assert_fails_with(self.lint(self.report(status="failed", gate="fail")), "E-REPORT-STATUS")

    def test_failed_with_unknown_root_cause(self):
        signal = ("\n## Failure signal (only if Status = failed — delete this section otherwise)\n\n"
                  "- Trigger: system\n- Root cause: meta gap\n- Suggested mode: meta\n- Target files: SKILL.md\n")
        self.assert_fails_with(self.lint(self.report(status="failed", gate="fail", extra=signal)), "E-REPORT-SIGNAL")

    def test_failed_report_with_valid_signal_passes(self):
        signal = ("\n## Failure signal (only if Status = failed — delete this section otherwise)\n\n"
                  "- Trigger: system\n- Root cause: runtime mismatch\n- Suggested mode: instance-only\n"
                  "- Target files: harness-designs/unittest-alias-harness/HARNESS_DESIGN.md\n")
        rc, out = self.lint(self.report(status="failed", gate="fail", extra=signal))
        self.assertEqual(rc, 0, out)

    def test_unfilled_template_fails(self):
        rc, out = run_lint(REPORT_TEMPLATE, cmd="report")
        self.assertEqual(rc, 1, out)
        for code in ("E-REPORT-FIELD", "E-PLACEHOLDER"):
            self.assertIn("ERROR " + code, out)


class SkillLintTest(unittest.TestCase):
    """`harness_lint.py skill` — the frontmatter check that replaced skill-creator's quick_validate."""

    GOOD = "---\nname: demo-skill\ndescription: Does one thing well. Use when you need that thing.\n---\n\n# Demo\n"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def lint(self, text, folder="demo-skill"):
        d = Path(self.tmp.name) / folder
        d.mkdir()
        (d / "SKILL.md").write_text(text, encoding="utf-8")
        return run_lint(d, cmd="skill")

    def assert_fails_with(self, result, code):
        rc, out = result
        self.assertEqual(rc, 1, out)
        self.assertIn("ERROR " + code, out)

    def test_every_skill_in_the_repo_passes(self):
        dirs = sorted(str(p.parent) for p in list(REPO.glob("skills/*/SKILL.md")) + list(REPO.glob("examples/skills/*/SKILL.md")))
        proc = subprocess.run([sys.executable, str(LINT), "skill", *dirs], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertNotIn("WARN", proc.stdout)

    def test_good_skill_passes(self):
        self.assertEqual(self.lint(self.GOOD)[0], 0)

    def test_block_scalar_and_quoted_values_pass(self):
        text = '---\nname: "demo-skill"\ndescription: >\n  Folded: colons are fine here,\n  across lines.\nmetadata:\n  owner: me\n---\n'
        rc, out = self.lint(text)
        self.assertEqual(rc, 0, out)

    def test_name_differs_from_folder(self):
        self.assert_fails_with(self.lint(self.GOOD, folder="other-name"), "E-SKILL-NAME")

    def test_name_not_kebab_case(self):
        self.assert_fails_with(self.lint(self.GOOD.replace("demo-skill", "Demo_Skill"), folder="Demo_Skill"), "E-SKILL-NAME")

    def test_unquoted_colon_in_description(self):
        self.assert_fails_with(self.lint(self.GOOD.replace("Use when", "Use: when")), "E-SKILL-YAML")

    def test_unquoted_colon_in_plain_multiline_continuation(self):
        text = "---\nname: demo-skill\ndescription: First line\n  second line: breaks yaml\n---\n"
        self.assert_fails_with(self.lint(text), "E-SKILL-YAML")

    def test_missing_description(self):
        self.assert_fails_with(self.lint("---\nname: demo-skill\n---\n"), "E-SKILL-DESC")

    def test_description_too_long(self):
        self.assert_fails_with(self.lint(self.GOOD.replace("Does one thing well.", "x" * 1100)), "E-SKILL-DESC")

    def test_angle_brackets_in_description(self):
        self.assert_fails_with(self.lint(self.GOOD.replace("that thing", "the <thing>")), "E-SKILL-DESC")

    def test_no_frontmatter(self):
        self.assert_fails_with(self.lint("# Demo\n"), "E-SKILL-YAML")

    def test_missing_skill_md(self):
        d = Path(self.tmp.name) / "empty-skill"
        d.mkdir()
        rc, out = run_lint(d, cmd="skill")
        self.assertEqual(rc, 1, out)
        self.assertIn("ERROR E-SKILL-FILE", out)

    def test_unknown_key_only_warns(self):
        rc, out = self.lint(self.GOOD.replace("---\n\n# Demo", "user-invocable: true\n---\n\n# Demo"))
        self.assertEqual(rc, 0, out)
        self.assertIn("WARN W-SKILL-KEY", out)


if __name__ == "__main__":
    unittest.main()
