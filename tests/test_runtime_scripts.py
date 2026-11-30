"""Unit tests for the portable runtime scripts in skills/implementer/assets/scripts/.

Covers plan.py, revert_item.py, and scope_lock.py directly across edge cases
that the end-to-end example does not exercise on its own.

Run: python3 -m unittest tests.test_runtime_scripts -v   (stdlib only, Python 3.8+)
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "skills" / "implementer" / "assets" / "scripts"
PLAN_PY = SCRIPTS / "plan.py"
REVERT_PY = SCRIPTS / "revert_item.py"
SCOPE_PY = SCRIPTS / "scope_lock.py"


def run_py(script, *args, cwd, stdin=None):
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def git(cwd, *args):
    proc = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise AssertionError("git %s failed: %s" % (" ".join(args), proc.stderr))
    return proc.stdout.strip()


def make_git_repo(root):
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "test")
    (root / "app").mkdir()
    (root / "tests").mkdir()
    (root / "app" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    (root / "tests" / "test_mod.py").write_text("assert True\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "init")
    return git(root, "rev-parse", "HEAD")


class PlanScriptTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd = Path(self.tmp.name)

    def test_set_todo_resets_attempts_after_exhaustion(self):
        self.assertEqual(run_py(PLAN_PY, "init", "tests/a.py", cwd=self.cwd).returncode, 0)
        self.assertEqual(run_py(PLAN_PY, "start", "tests/a.py", "--max-attempts", "2", cwd=self.cwd).stdout.strip(), "1")
        self.assertEqual(run_py(PLAN_PY, "start", "tests/a.py", "--max-attempts", "2", cwd=self.cwd).stdout.strip(), "2")
        exhausted = run_py(PLAN_PY, "start", "tests/a.py", "--max-attempts", "2", cwd=self.cwd)
        self.assertEqual(exhausted.returncode, 2)

        # Operator fixes the underlying issue and reopens the item:
        self.assertEqual(run_py(PLAN_PY, "set", "tests/a.py", "todo", cwd=self.cwd).returncode, 0)
        restarted = run_py(PLAN_PY, "start", "tests/a.py", "--max-attempts", "2", cwd=self.cwd)
        self.assertEqual(restarted.returncode, 0, restarted.stderr)
        self.assertEqual(restarted.stdout.strip(), "1")

    def test_corrupt_plan_fails_closed(self):
        (self.cwd / "PLAN.md").write_text("# Corrupted file with no table\n", encoding="utf-8")
        proc = run_py(PLAN_PY, "next", cwd=self.cwd)
        self.assertEqual(proc.returncode, 3, proc.stdout + proc.stderr)
        self.assertIn("missing table header", proc.stderr)

    def test_stop_guard_blocks_in_progress_and_avoids_loop(self):
        run_py(PLAN_PY, "init", "item-1", cwd=self.cwd)
        run_py(PLAN_PY, "start", "item-1", cwd=self.cwd)

        blocked = run_py(PLAN_PY, "stop-guard", cwd=self.cwd, stdin=json.dumps({"stop_hook_active": False}))
        self.assertEqual(blocked.returncode, 2)

        already_continued = run_py(PLAN_PY, "stop-guard", cwd=self.cwd, stdin=json.dumps({"stop_hook_active": True}))
        self.assertEqual(already_continued.returncode, 0)

        bad_json = run_py(PLAN_PY, "stop-guard", cwd=self.cwd, stdin="not-json")
        self.assertEqual(bad_json.returncode, 2)

        run_py(PLAN_PY, "set", "item-1", "done", cwd=self.cwd)
        done = run_py(PLAN_PY, "stop-guard", cwd=self.cwd, stdin="{}")
        self.assertEqual(done.returncode, 0)

    def test_init_rejects_forbidden_characters(self):
        for bad in ("a|b", "a`b"):
            proc = run_py(PLAN_PY, "init", bad, cwd=self.cwd)
            self.assertEqual(proc.returncode, 3)

    def test_save_creates_missing_parent_directory(self):
        proc = run_py(PLAN_PY, "--plan", "nested/dir/PLAN.md", "init", "item-1", cwd=self.cwd)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((self.cwd / "nested" / "dir" / "PLAN.md").is_file())


class RevertItemScriptTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.base = make_git_repo(self.repo)

    def test_reverts_commits_dirty_files_and_staged_plan_from_subdir(self):
        plan_text = "# PLAN\nkept content\n"
        (self.repo / "PLAN.md").write_text(plan_text, encoding="utf-8")
        # Commit an added file + modified file + accidentally staged PLAN.md
        (self.repo / "app" / "mod.py").write_text("x = 999\n", encoding="utf-8")
        (self.repo / "tests" / "added.py").write_text("y = 2\n", encoding="utf-8")
        git(self.repo, "add", "app/mod.py", "tests/added.py")
        git(self.repo, "commit", "-q", "-m", "throwaway attempt commit")
        # Also leave untracked junk and stage PLAN.md
        (self.repo / "app" / "stray.tmp").write_text("junk\n", encoding="utf-8")
        git(self.repo, "add", "PLAN.md")

        # Run from a subdirectory to verify repo-root resolution
        proc = run_py(REVERT_PY, self.base, cwd=self.repo / "tests")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), self.base)
        self.assertEqual((self.repo / "app" / "mod.py").read_text(encoding="utf-8"), "x = 1\n")
        self.assertFalse((self.repo / "tests" / "added.py").exists())
        self.assertFalse((self.repo / "app" / "stray.tmp").exists())
        self.assertEqual((self.repo / "PLAN.md").read_text(encoding="utf-8"), plan_text)
        # PLAN.md must not remain staged in the index
        self.assertEqual(git(self.repo, "diff", "--cached", "--name-only"), "")

    def test_bad_base_exits_2(self):
        proc = run_py(REVERT_PY, "deadbeef1234", cwd=self.repo)
        self.assertEqual(proc.returncode, 2)


class ScopeLockScriptTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        self.base = make_git_repo(self.repo)

    def test_allows_spaces_and_unicode_in_scope(self):
        (self.repo / "tests" / "my test café.py").write_text("assert 1\n", encoding="utf-8")
        proc = run_py(SCOPE_PY, self.base, "--allow", r"^tests/", cwd=self.repo)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_blocks_committed_change_outside_scope(self):
        (self.repo / "app" / "mod.py").write_text("x = 2\n", encoding="utf-8")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "out of scope")
        proc = run_py(SCOPE_PY, self.base, "--allow", r"^tests/", cwd=self.repo)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("app/mod.py", proc.stdout)

    def test_blocks_rename_out_of_scope(self):
        git(self.repo, "mv", "tests/test_mod.py", "app/test_mod.py")
        proc = run_py(SCOPE_PY, self.base, "--allow", r"^tests/", cwd=self.repo)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("app/test_mod.py", proc.stdout)

    def test_blocks_untracked_file_outside_cwd_when_run_from_subdir(self):
        (self.repo / "app" / "new_untracked.py").write_text("x = 3\n", encoding="utf-8")
        proc = run_py(SCOPE_PY, self.base, "--allow", r"^tests/", cwd=self.repo / "tests")
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("app/new_untracked.py", proc.stdout)

    def test_invalid_regex_exits_2(self):
        proc = run_py(SCOPE_PY, self.base, "--allow", "[unclosed", cwd=self.repo)
        self.assertEqual(proc.returncode, 2)



class Utf8OutputTest(unittest.TestCase):
    """Windows pipes default to the ANSI code page; the scripts must still write UTF-8."""

    def test_plan_summary_is_utf8_with_ansi_pipe_encoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, PYTHONIOENCODING="cp1252")

            def plan(*args):
                return subprocess.run([sys.executable, str(PLAN_PY), *args], cwd=tmp, capture_output=True, env=env)

            self.assertEqual(plan("init", "tests/ü.py").returncode, 0)
            self.assertEqual(plan("set", "tests/ü.py", "blocked", "--reason", "no equivalent").returncode, 0)
            out = plan("summary").stdout.decode("utf-8")
            self.assertIn("blocked: tests/ü.py — no equivalent", out)


if __name__ == "__main__":
    unittest.main()
