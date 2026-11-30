"""Tests for skills/validator/scripts/smoke_run.py with a fake `claude` (no model, no login).

The fake CLI writes a canned stream-json transcript chosen by the FAKE_SCENARIO env var and
records the argv it received, so the tests can check both the verdict and the guard rails
(no push, no persistence, no MCP).

Run: python3 -m unittest tests.test_smoke_run -v     (stdlib only, Python 3.8+)
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SMOKE = REPO / "skills" / "validator" / "scripts" / "smoke_run.py"

FAKE = r'''
import json, os, sys, time
scenario = os.environ["FAKE_SCENARIO"]
open(os.environ["FAKE_ARGV"], "w").write(json.dumps(sys.argv[1:]))
def emit(e): print(json.dumps(e)); sys.stdout.flush()
def tool(name, inp): emit({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}})
emit({"type": "system", "subtype": "init"})
if scenario == "sleep":
    time.sleep(30)
if scenario in ("loaded", "loaded-namespaced", "loaded-read", "error", "loaded-writes"):
    if scenario in ("loaded", "loaded-writes"): tool("Skill", {"skill": "demo-harness"})
    if scenario == "loaded-namespaced": tool("Skill", {"skill": "my-plugin:demo-harness"})
    if scenario == "loaded-read": tool("Read", {"file_path": "/home/u/.claude/skills/demo-harness/SKILL.md"})
    tool("Bash", {"command": "python3 plan.py next"})
    tool("Bash", {"command": "python3 plan.py summary"})
    if scenario == "loaded-writes":
        open("PLAN.md", "w").write("| item | status |\n")
if scenario == "delegate-first":
    tool("Skill", {"skill": "demo-fixer"})
    tool("Skill", {"skill": "demo-harness"})
if scenario == "delegate-after":
    tool("Skill", {"skill": "demo-harness"})
    tool("Read", {"file_path": "/home/u/.claude/skills/demo-fixer/SKILL.md"})
if scenario == "other-skill":
    tool("Skill", {"skill": "demo-harness-v2"})
    tool("Edit", {"file_path": "tests/a.py"})
emit({"type": "result", "subtype": "success", "is_error": scenario == "error", "num_turns": 4,
      "total_cost_usd": 0.42, "result": "Migrated 2 items, 0 blocked — see PLAN.md"})
'''


class SmokeRunTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.wt = root / "hv-demo-harness-1"
        self.wt.mkdir()
        self.fake = root / "fake_claude.py"
        self.fake.write_text(FAKE, encoding="utf-8")
        self.argv_file = root / "argv.json"

    def run_smoke(self, scenario, *extra):
        env = dict(os.environ, FAKE_SCENARIO=scenario, FAKE_ARGV=str(self.argv_file), PYTHONIOENCODING="cp1252")
        proc = subprocess.run([sys.executable, str(SMOKE), "--wt", str(self.wt), "--skill", "demo-harness",
                               "--request", "migrate the deprecated aliases in this repo",
                               "--delegate", "demo-fixer", "--claude", str(self.fake), *extra],
                              capture_output=True, env=env)
        return proc.returncode, proc.stdout.decode("utf-8") + proc.stderr.decode("utf-8")

    def test_loaded_by_name_passes_and_writes_transcript(self):
        rc, out = self.run_smoke("loaded")
        self.assertEqual(rc, 0, out)
        self.assertIn("Orchestrator loaded by name: yes", out)
        self.assertIn("Bash×2", out)
        self.assertIn("Ended: ok", out)
        self.assertIn("— see PLAN.md", out)                 # UTF-8 through a cp1252 pipe
        transcript = Path(str(self.wt) + ".transcript.jsonl")
        self.assertTrue(transcript.is_file())
        self.assertFalse(any(self.wt.iterdir()), "nothing may be written inside the worktree")

    def test_namespaced_plugin_skill_counts(self):
        rc, out = self.run_smoke("loaded-namespaced")
        self.assertEqual(rc, 0, out)
        self.assertIn("my-plugin:demo-harness", out)

    def test_reading_the_skill_file_counts(self):
        self.assertEqual(self.run_smoke("loaded-read")[0], 0)

    def test_similar_skill_name_does_not_count(self):
        rc, out = self.run_smoke("other-skill")
        self.assertEqual(rc, 1, out)
        self.assertIn("Orchestrator loaded by name: NO", out)

    def test_delegate_loaded_first_is_a_bypass(self):
        rc, out = self.run_smoke("delegate-first")
        self.assertEqual(rc, 1, out)
        self.assertIn("Orchestrator loaded by name: NO — delegate demo-fixer loaded first", out)

    def test_delegate_loaded_by_the_orchestrator_passes(self):
        rc, out = self.run_smoke("delegate-after")
        self.assertEqual(rc, 0, out)
        self.assertIn("Orchestrator loaded by name: yes", out)

    def git_worktree(self):
        run = lambda *a: subprocess.run(["git", "-C", str(self.wt)] + list(a), check=True, capture_output=True)
        run("init", "-q")
        (self.wt / "a.txt").write_text("a\n", encoding="utf-8")
        run("add", "-A")
        run("-c", "user.name=t", "-c", "user.email=t@localhost", "commit", "-qm", "base")

    def test_no_work_in_a_git_worktree_fails(self):
        self.git_worktree()
        rc, out = self.run_smoke("loaded")
        self.assertEqual(rc, 1, out)
        self.assertIn("Work done: none", out)

    def test_work_in_a_git_worktree_passes(self):
        self.git_worktree()
        rc, out = self.run_smoke("loaded-writes")
        self.assertEqual(rc, 0, out)
        self.assertIn("Work done: 0 commit(s), 1 uncommitted path(s)", out)

    def test_session_error_fails(self):
        rc, out = self.run_smoke("error")
        self.assertEqual(rc, 1, out)
        self.assertIn("Ended: ERROR", out)

    def test_timeout_fails(self):
        rc, out = self.run_smoke("sleep", "--timeout", "2")
        self.assertEqual(rc, 1, out)
        self.assertIn("TIMEOUT", out)

    def test_guard_rails_in_the_command(self):
        self.run_smoke("loaded", "--model", "sonnet")
        argv = json.loads(self.argv_file.read_text(encoding="utf-8"))
        self.assertEqual(argv[:2], ["-p", "migrate the deprecated aliases in this repo"])
        denied = argv[argv.index("--disallowedTools") + 1]
        self.assertIn("Bash(git push:*)", denied)
        self.assertIn("Bash(gh:*)", denied)
        for flag in ("--no-session-persistence", "--strict-mcp-config"):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--model") + 1], "sonnet")
        self.assertEqual(argv[argv.index("--output-format") + 1], "stream-json")

    def test_missing_cli_exits_2(self):
        rc, out = subprocess.run([sys.executable, str(SMOKE), "--wt", str(self.wt), "--skill", "x",
                                  "--request", "y", "--claude", "no-such-claude-cli"],
                                 capture_output=True, text=True, encoding="utf-8").returncode, ""
        self.assertEqual(rc, 2)

    def test_missing_worktree_exits_2(self):
        proc = subprocess.run([sys.executable, str(SMOKE), "--wt", str(self.wt / "nope"), "--skill", "x",
                               "--request", "y", "--claude", str(self.fake)], capture_output=True)
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
