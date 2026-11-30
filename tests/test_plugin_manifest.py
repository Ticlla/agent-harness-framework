"""Checks for the Claude Code plugin manifests in .claude-plugin/ (stdlib only, no Node).

CI also runs the official `claude plugin validate .`; these tests catch the mistakes that
validator cannot know are mistakes for this repo: the plugin exposing the wrong skills
(e.g. the worked example's), names or versions drifting between the two manifests.

Run: python3 -m unittest tests.test_plugin_manifest -v
"""

import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / ".claude-plugin" / "plugin.json"
MARKETPLACE = REPO / ".claude-plugin" / "marketplace.json"
EXPECTED_SKILLS = {"designer", "implementer", "validator", "enhancer", "prompt-engineering"}


class PluginManifestTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.plugin = json.loads(PLUGIN.read_text(encoding="utf-8"))
        cls.market = json.loads(MARKETPLACE.read_text(encoding="utf-8"))

    def test_plugin_identity(self):
        self.assertEqual(self.plugin["name"], "harness-framework")
        self.assertRegex(self.plugin["version"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(self.plugin["description"])

    def test_marketplace_lists_this_repo_as_the_plugin(self):
        entries = self.market["plugins"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["name"], self.plugin["name"])
        self.assertEqual(entries[0]["source"], "./")
        self.assertNotIn("version", entries[0], "keep the version only in plugin.json")

    def test_exposed_skills_are_exactly_the_framework_skills(self):
        # The plugin auto-discovers skills/*/SKILL.md; examples/skills must stay outside it.
        found = {p.parent.name for p in (REPO / "skills").glob("*/SKILL.md")}
        self.assertEqual(found, EXPECTED_SKILLS)
        self.assertNotIn("skills", self.plugin, "skills/ is auto-discovered; listing it would override discovery")

    def test_installers_ship_the_same_skills(self):
        sh = (REPO / "scripts" / "install.sh").read_text(encoding="utf-8")
        ps = (REPO / "scripts" / "install.ps1").read_text(encoding="utf-8")
        sh_set = set(re.search(r'^DEFAULT_SKILLS="([^"]+)"', sh, re.M).group(1).split(","))
        ps_set = set(re.search(r"^\$DefaultSkills = '([^']+)'", ps, re.M).group(1).split(","))
        self.assertEqual(sh_set, EXPECTED_SKILLS)
        self.assertEqual(ps_set, EXPECTED_SKILLS)

    def test_readme_has_the_one_step_install_line(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        self.assertIn("/plugin install %s --marketplace Ticlla/agent-harness-framework" % self.plugin["name"], readme)

    def test_changelog_has_entry_for_plugin_version(self):
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        pattern = re.compile(r"^## \[%s\] - \d{4}-\d{2}-\d{2}$" % re.escape(self.plugin["version"]), re.M)
        self.assertRegex(
            changelog,
            pattern,
            "CHANGELOG.md must have a dated section matching plugin.json version",
        )


if __name__ == "__main__":
    unittest.main()
