"""End-to-end replay of the worked example (examples/README.md).

Copies examples/demo-target into a temp git repo and replays, without a model:
- the validator's worktree commands, read from skills/validator/references/smoke-run-worktree.md;
- the orchestrator's per-item loop from examples/skills/unittest-alias-harness/SKILL.md, with the
  gate commands read from its "## Verification gates" block — so editing a documented command
  into something broken fails this test;
- an interrupted session followed by a resume, a delegate refusal, a gate failing until the
  attempt bound blocks the item, and proof that every gate can fail.

What it cannot prove: that a model follows SKILL.md. That is the validator's job (a real run
with an operator's sign-off).

Run: python3 -m unittest tests.test_example_e2e -v     (needs git and bash; stdlib only)
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ORCH = REPO / "examples" / "skills" / "unittest-alias-harness"
FIXER = REPO / "examples" / "skills" / "unittest-alias-fixer" / "scripts" / "fix_aliases.py"
TARGET_SRC = REPO / "examples" / "demo-target"
SMOKE_DOC = REPO / "skills" / "validator" / "references" / "smoke-run-worktree.md"
PY = '"%s"' % sys.executable
MAX_ATTEMPTS = "2"


def bash_lines(markdown, section=None):
    """Non-comment lines of the ```bash blocks (optionally only under one '## ' section)."""
    text = markdown
    if section:
        start = text.index("## " + section)
        nxt = text.find("\n## ", start + 3)
        text = text[start:nxt if nxt != -1 else len(text)]
    lines = []
    for block in re.findall(r"```bash\n(.*?)```", text, re.S):
        lines += [ln.strip() for ln in block.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    return lines


def sh(cmd, cwd, stdin=None):
    return subprocess.run(["bash", "-c", cmd], cwd=str(cwd), input=stdin, capture_output=True, text=True)


def git(cwd, *args):
    proc = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)
    if proc.returncode != 0:
        raise AssertionError("git %s failed: %s" % (" ".join(args), proc.stderr))
    return proc.stdout.strip()


class ExampleEndToEnd(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="ahf-e2e-"))
        cls.target = cls.tmp / "target"
        shutil.copytree(str(TARGET_SRC), str(cls.target))
        git(cls.target, "init", "-q", "-b", "main")
        git(cls.target, "config", "user.email", "e2e@example.invalid")
        git(cls.target, "config", "user.name", "e2e")
        git(cls.target, "add", "-A")
        git(cls.target, "commit", "-q", "-m", "demo target")
        cls.originals = {p.relative_to(cls.target).as_posix(): p.read_text(encoding="utf-8")
                         for p in (cls.target / "tests").glob("*.py")}

        # Validator smoke-run setup, using the documented commands.
        cls.wt = cls.tmp / "hv-unittest-alias-harness-20261130000000"
        doc = bash_lines(SMOKE_DOC.read_text(encoding="utf-8"))
        cls.doc = {
            "add": next(l for l in doc if "worktree add --detach" in l),
            "refs_before": next(l for l in doc if "refs-before" in l and ">" in l and "grep" not in l),
            "refs_new": next(l for l in doc if "grep -vxF" in l),
            "remove": next(l for l in doc if "worktree remove" in l),
            "prune": next(l for l in doc if l.endswith("worktree prune")),
        }
        for step in ("refs_before", "add"):
            proc = sh(cls.fill_doc(cls.doc[step]), cls.tmp)
            assert proc.returncode == 0, "%s: %s" % (step, proc.stderr)
        cls.base0 = git(cls.wt, "rev-parse", "HEAD")

        skill_md = (ORCH / "SKILL.md").read_text(encoding="utf-8")
        cls.gates = bash_lines(skill_md, "Verification gates")
        assert len(cls.gates) >= 5, cls.gates
        # The per-item commit, exactly as the orchestrator SKILL.md documents it (step "All pass").
        cls.commit_cmd = re.search(r"All pass → `([^`]+)`", skill_md).group(1)
        cls.log = []

        # Session 1 is interrupted mid-item (leaving dirty partial edits); session 2 resumes and cleans them.
        cls.first = cls.run_harness(interrupt_after_starts=2)
        cls.in_progress_after_crash = cls.plan("next").stdout.strip()
        cls.stop_guard_rc = cls.plan("stop-guard", stdin=json.dumps({"stop_hook_active": False})).returncode
        cls.second = cls.run_harness()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(str(cls.tmp), ignore_errors=True)

    # --- helpers --------------------------------------------------------------

    @classmethod
    def fill_doc(cls, cmd):
        return (cmd.replace("<target>", str(cls.target)).replace("<wt>", str(cls.wt))
                .replace("<base>", "main"))

    @classmethod
    def plan(cls, *args, stdin=None):
        return subprocess.run([sys.executable, str(ORCH / "scripts" / "plan.py"), *args], cwd=str(cls.wt),
                              input=stdin, capture_output=True, text=True)

    @classmethod
    def script(cls, name, *args, cwd=None, stdin=None):
        return subprocess.run([sys.executable, str(ORCH / "scripts" / name), *args], cwd=str(cwd or cls.wt),
                              input=stdin, capture_output=True, text=True)

    @classmethod
    def fill_gate(cls, cmd, item, base):
        module = item[:-3].replace("/", ".")
        return (cmd.replace("python3 ", PY + " ").replace("<skill>", str(ORCH))
                .replace("<item>", item).replace("<module>", module).replace("<base>", base))

    @classmethod
    def run_harness(cls, interrupt_after_starts=None):
        """The per-item loop of the orchestrator SKILL.md, step by step. Returns #starts."""
        worklist = cls.script("aliases.py", "list").stdout
        assert cls.plan("init", "-", stdin=worklist).returncode == 0
        starts = 0
        while True:
            nxt = cls.plan("next")
            if nxt.returncode == 1:
                return starts
            item = nxt.stdout.strip()
            start = cls.plan("start", item, "--max-attempts", MAX_ATTEMPTS)
            if start.returncode == 2:
                cls.log.append((item, "attempts spent"))
                continue
            assert start.returncode == 0, start.stderr
            starts += 1
            if interrupt_after_starts and starts == interrupt_after_starts:
                # Simulate a crash mid-edit (dirty tracked file + stray untracked file).
                (cls.wt / item).write_text("# crashed mid-edit\n", encoding="utf-8")
                (cls.wt / "demo" / "stray_crash.tmp").write_text("junk\n", encoding="utf-8")
                return starts
            assert cls.script("revert_item.py", "HEAD").returncode == 0
            base = git(cls.wt, "rev-parse", "HEAD")
            fix = subprocess.run([sys.executable, str(FIXER), item], cwd=str(cls.wt), capture_output=True, text=True)
            if fix.returncode == 3:
                assert cls.script("revert_item.py", base).returncode == 0
                cls.plan("set", item, "blocked", "--reason", fix.stderr.strip().splitlines()[0])
                cls.log.append((item, "delegate refused"))
                continue
            assert fix.returncode == 0, fix.stderr
            failed = None
            for gate in cls.gates:
                if sh(cls.fill_gate(gate, item, base), cls.wt).returncode != 0:
                    failed = gate
                    break
            if failed is None:
                commit = sh(cls.fill_gate(cls.commit_cmd, item, base), cls.wt)
                assert commit.returncode == 0, commit.stdout + commit.stderr
                cls.plan("set", item, "done")
                cls.log.append((item, "done"))
            else:
                assert cls.script("revert_item.py", base).returncode == 0
                cls.plan("note", item, "gate failed: " + failed.split()[0:4][-1])
                cls.log.append((item, "gate failed"))

    def plan_rows(self):
        rows = {}
        for line in (self.wt / "PLAN.md").read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\| `([^`]+)` \| ([\w-]+) \| (\d+) \| (.*) \|$", line)
            if m:
                rows[m.group(1)] = (m.group(2), int(m.group(3)), m.group(4))
        return rows

    # --- outcome --------------------------------------------------------------

    def test_worklist_is_deterministic_and_skips_clean_files(self):
        listed = self.script("aliases.py", "list", cwd=self.target).stdout.split()
        self.assertEqual(listed, ["tests/test_calc.py", "tests/test_config.py",
                                  "tests/test_legacy.py", "tests/test_text.py"])

    def test_plan_outcome(self):
        rows = self.plan_rows()
        self.assertEqual({k: v[0] for k, v in rows.items()}, {
            "tests/test_calc.py": "done",
            "tests/test_config.py": "blocked",
            "tests/test_legacy.py": "blocked",
            "tests/test_text.py": "done",
        })
        self.assertIn("assertDictContainsSubset", rows["tests/test_config.py"][2])
        self.assertEqual(rows["tests/test_legacy.py"][1], 2)           # bounded: exactly 2 attempts
        self.assertIn("attempts exhausted", rows["tests/test_legacy.py"][2])

    def test_interrupted_session_resumes_the_same_item(self):
        self.assertEqual(self.first, 2)
        self.assertEqual(self.in_progress_after_crash, "tests/test_config.py")
        self.assertEqual(self.stop_guard_rc, 2, "Stop hook must block while an item is in progress")
        self.assertEqual(self.plan_rows()["tests/test_config.py"][1], 2)  # the crashed attempt counted

    def test_done_items_pass_without_deprecated_aliases(self):
        for module in ("tests.test_calc", "tests.test_text"):
            proc = subprocess.run([sys.executable, "-W", "error::DeprecationWarning", "-m", "unittest", module],
                                  cwd=str(self.wt), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_blocked_items_are_left_untouched(self):
        for item in ("tests/test_config.py", "tests/test_legacy.py"):
            self.assertEqual((self.wt / item).read_text(encoding="utf-8"), self.originals[item], item)

    def test_one_commit_per_done_item_and_whole_run_in_scope(self):
        self.assertEqual(git(self.wt, "rev-list", "--count", "%s..HEAD" % self.base0), "2")
        lock = self.script("scope_lock.py", self.base0, "--allow", "^tests/", "--allow", r"^PLAN\.md$")
        self.assertEqual(lock.returncode, 0, lock.stdout)
        self.assertEqual(git(self.wt, "diff", "--name-only", self.base0, "--", "demo"), "")
        self.assertFalse((self.wt / "demo" / "stray_crash.tmp").exists(), "resume must clean crash leftovers")
        self.assertEqual(git(self.wt, "ls-files", "PLAN.md"), "", "PLAN.md must stay out of target git history")
        committed = git(self.wt, "diff", "--name-only", self.base0, "HEAD").splitlines()
        self.assertNotIn("PLAN.md", committed)

    def test_rerun_is_idempotent(self):
        before = (self.wt / "PLAN.md").read_text(encoding="utf-8")
        self.assertEqual(self.run_harness(), 0)
        self.assertEqual((self.wt / "PLAN.md").read_text(encoding="utf-8"), before)

    # --- every gate can fail (gate-rules.md §9) -------------------------------

    def test_every_gate_can_fail(self):
        wt2 = self.tmp / "hv-unittest-alias-harness-sensitivity"
        git(self.target, "worktree", "add", "-q", "--detach", str(wt2), "main")
        try:
            base = git(wt2, "rev-parse", "HEAD")
            item = "tests/test_calc.py"
            run_gate, flake_gate, alias_gate, parity_gate, scope_gate = [
                self.fill_gate(g, item, base) for g in self.gates[:5]]

            # Before the migration: the run, flake and no-alias gates fail.
            for gate in (run_gate, flake_gate, alias_gate):
                self.assertNotEqual(sh(gate, wt2).returncode, 0, gate)
            # After the delegate: all five pass.
            subprocess.run([sys.executable, str(FIXER), item], cwd=str(wt2), check=True, capture_output=True)
            for gate in (run_gate, flake_gate, alias_gate, parity_gate, scope_gate):
                self.assertEqual(sh(gate, wt2).returncode, 0, gate)
            # A dropped assertion fails parity; an app-code edit fails the scope lock.
            path = wt2 / item
            path.write_text(path.read_text(encoding="utf-8").replace(
                "        self.assertNotEqual(calc.add(2, 2), 5)\n", ""), encoding="utf-8")
            self.assertEqual(sh(parity_gate, wt2).returncode, 1)
            (wt2 / "demo" / "calc.py").write_text("def add(a, b):\n    return 0\n", encoding="utf-8")
            self.assertEqual(sh(scope_gate, wt2).returncode, 1)
        finally:
            git(self.target, "worktree", "remove", "--force", str(wt2))

    # --- teardown, as documented (isolated worktree, order-independent) -------

    def test_crash_after_commit_before_done_resumes_cleanly(self):
        # The session dies between the item's commit and `plan.py set done`. On resume nothing is
        # left to commit; the documented commit command must treat that as success, not failure.
        wt2 = self.tmp / "hv-unittest-alias-harness-commit-crash"
        git(self.target, "worktree", "add", "-q", "--detach", str(wt2), "main")
        try:
            item = "tests/test_calc.py"

            def plan(*args):
                return self.script("plan.py", *args, cwd=wt2)

            def attempt():
                self.assertEqual(plan("start", item, "--max-attempts", MAX_ATTEMPTS).returncode, 0)
                self.assertEqual(self.script("revert_item.py", "HEAD", cwd=wt2).returncode, 0)
                base = git(wt2, "rev-parse", "HEAD")
                subprocess.run([sys.executable, str(FIXER), item], cwd=str(wt2), check=True, capture_output=True)
                for gate in self.gates:
                    self.assertEqual(sh(self.fill_gate(gate, item, base), wt2).returncode, 0, gate)
                return sh(self.fill_gate(self.commit_cmd, item, base), wt2)

            self.assertEqual(plan("init", item).returncode, 0)
            first = attempt()                      # commit lands; the session dies before `set done`
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            second = attempt()                     # resumed attempt: nothing staged
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertEqual(plan("set", item, "done").returncode, 0)
            self.assertEqual(git(wt2, "rev-list", "--count", "main..HEAD"), "1")
        finally:
            git(self.target, "worktree", "remove", "--force", str(wt2))

    def test_documented_teardown_leaves_target_clean(self):
        wt_td = self.tmp / "hv-unittest-alias-harness-teardown"
        fill = lambda cmd: (cmd.replace("<target>", str(self.target)).replace("<wt>", str(wt_td))
                            .replace("<base>", "main"))
        for step in ("refs_before", "add"):
            proc = sh(fill(self.doc[step]), self.tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
        before_count = git(self.target, "worktree", "list", "--porcelain").count("worktree ")
        for step in ("remove", "prune"):
            proc = sh(fill(self.doc[step]), self.tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
        new_branches = sh(fill(self.doc["refs_new"]), self.tmp).stdout.strip()
        self.assertEqual(new_branches, "", "the run must not leave branches behind")
        self.assertEqual(git(self.target, "worktree", "list", "--porcelain").count("worktree "), before_count - 1)
        self.assertEqual(git(self.target, "status", "--porcelain"), "")
        self.assertFalse(wt_td.exists())


if __name__ == "__main__":
    unittest.main()
