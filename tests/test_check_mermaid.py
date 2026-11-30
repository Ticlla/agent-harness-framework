"""Unit tests for scripts/check_mermaid.py (no Node.js / Chromium required).

Verifies placeholder substitution does not mangle Mermaid decision diamonds or hexagons,
resolved executable paths are returned for Windows compatibility, and UTF-8 output works
under ANSI pipe encodings.

Run: python3 -m unittest tests.test_check_mermaid -v   (stdlib only, Python 3.8+)
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "check_mermaid.py"

spec = importlib.util.spec_from_file_location("check_mermaid", str(SCRIPT))
check_mermaid = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_mermaid)


class CheckMermaidTest(unittest.TestCase):

    def test_sanitize_replaces_template_placeholders_only(self):
        src = (
            "flowchart TD\n"
            "  OR[{proposed-skill-name}] --> D1[{DELEGATE_1}]\n"
            "  OR --> N[{ORCHESTRATOR_NAME}]\n"
            "  D1 --> Check{Valid}\n"
            "  Check -->|yes| Done{OK}\n"
            "  Check -->|no| Hex{{Retry}}\n"
            "  Check -->|loop| Ask{More work?}\n"
        )
        out = check_mermaid.sanitize_source(src)
        self.assertIn("OR[proposed-skill-name] --> D1[DELEGATE_1]", out)
        self.assertIn("OR --> N[ORCHESTRATOR_NAME]", out)
        # Valid Mermaid decision diamonds and hexagons must stay intact:
        self.assertIn("Check{Valid}", out)
        self.assertIn("Done{OK}", out)
        self.assertIn("Hex{{Retry}}", out)
        self.assertIn("Ask{More work?}", out)

    def test_not_a_diagram_matches_whole_body_placeholder_or_ellipsis(self):
        self.assertTrue(check_mermaid.NOT_A_DIAGRAM.match("{EMBED_BATCH_FLOWCHART_FROM_SECTION_14}"))
        self.assertTrue(check_mermaid.NOT_A_DIAGRAM.match("..."))
        self.assertIsNone(check_mermaid.NOT_A_DIAGRAM.match("flowchart TD\n  A --> B"))

    def test_mermaid_cli_returns_resolved_path_from_which(self):
        with mock.patch.object(check_mermaid.shutil, "which", side_effect=[r"C:\npm\mmdc.cmd"]):
            self.assertEqual(check_mermaid.mermaid_cli(), [r"C:\npm\mmdc.cmd"])
        with mock.patch.object(check_mermaid.shutil, "which", side_effect=[None, r"C:\nodejs\npx.cmd"]):
            self.assertEqual(check_mermaid.mermaid_cli(), [r"C:\nodejs\npx.cmd", "-y", "@mermaid-js/mermaid-cli@11"])
        with mock.patch.object(check_mermaid.shutil, "which", return_value=None):
            self.assertIsNone(check_mermaid.mermaid_cli())

    def test_diagrams_discovery_finds_repo_diagrams(self):
        found = check_mermaid.diagrams()
        labels = [label for label, _ in found]
        self.assertIn("docs/harness-framework/runtime.mmd", labels)
        self.assertTrue(any(l.startswith("harness-designs/unittest-alias-harness/HARNESS_DESIGN.md#") for l in labels))


class Utf8OutputTest(unittest.TestCase):
    """The docstring's promise: UTF-8 output even when the pipe defaults to an ANSI code page."""

    def test_failure_output_is_utf8_with_ansi_pipe_encoding(self):
        # A fake mermaid-cli that fails with a non-ASCII message (written as UTF-8 bytes, like mmdc).
        fake_cli = [sys.executable, "-c",
                    "import sys; sys.stdout.buffer.write('Parse error near \u00a7 \u2014 arrow\\n'.encode('utf-8'));"
                    " sys.exit(1)"]
        driver = (
            "import importlib.util, sys\n"
            "spec = importlib.util.spec_from_file_location('check_mermaid', %r)\n"
            "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
            "m.mermaid_cli = lambda: %r\n"
            "m.diagrams = lambda: [('demo.md#0', 'flowchart TD\\n  A --> B')]\n"
            "sys.exit(m.main())\n" % (str(SCRIPT), fake_cli)
        )
        with tempfile.TemporaryDirectory() as tmp:
            script = os.path.join(tmp, "driver.py")
            with open(script, "w", encoding="utf-8") as fh:
                fh.write(driver)
            env = dict(os.environ, PYTHONIOENCODING="cp1252")
            proc = subprocess.run([sys.executable, script], capture_output=True, env=env)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        out = proc.stdout.decode("utf-8")       # raises if check_mermaid wrote cp1252 bytes
        self.assertIn("FAIL  demo.md#0", out)
        self.assertIn("\u00a7 \u2014 arrow", out)


if __name__ == "__main__":
    unittest.main()
