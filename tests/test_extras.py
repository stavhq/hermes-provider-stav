"""Offline checks for what the plugin ships beside the provider: the setup
text for the Stav MCP server and the Stav skills.

Hermes gives a ``kind: model-provider`` plugin no way to register an MCP
server or skills from code (its ``register(ctx)`` is never called), so the
plugin ships the skills as files and tells the person the two config lines.
These tests keep that text exact.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "stav"
SKILLS = PLUGIN / "skills"
DOCS = (PLUGIN / "after-install.md", ROOT / "README.md")

MCP_LINE = (
    "hermes config set mcp_servers.stav '{url: \"https://stav.ai/mcp\", auth: oauth, trust: untrusted}'"
)
LOGIN_LINE = "hermes mcp login stav"
SKILLS_LINE = (
    "hermes config set skills.external_dirs '[\"~/.hermes/plugins/stav/skills\"]'"
)


def _frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        return {}
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and not line.startswith((" ", "\t")):
            fields[key.strip()] = value.strip().strip("'\"")
    return fields


class SetupTextTests(unittest.TestCase):
    def test_docs_give_the_mcp_server_and_sign_in(self) -> None:
        for doc in DOCS:
            text = doc.read_text(encoding="utf-8")
            with self.subTest(doc=doc.name):
                self.assertIn(MCP_LINE, text)
                self.assertIn(LOGIN_LINE, text)
                self.assertIn(SKILLS_LINE, text)

    def test_no_key_in_the_mcp_setup(self) -> None:
        # The MCP server signs in with OAuth; a key never goes in its config.
        for doc in DOCS:
            for line in doc.read_text(encoding="utf-8").splitlines():
                if "mcp_servers" in line:
                    with self.subTest(doc=doc.name, line=line):
                        self.assertNotRegex(line, r"(?i)api[_-]?key|bearer|sk_stav_")

    def test_manifest_stays_a_model_provider(self) -> None:
        manifest = (PLUGIN / "plugin.yaml").read_text(encoding="utf-8")
        self.assertRegex(manifest, r"(?m)^kind: model-provider$")


class SkillFilesTests(unittest.TestCase):
    """The skills are copied in by stav-code's publish workflow; check their shape."""

    def test_each_skill_has_a_named_skill_md(self) -> None:
        if not SKILLS.is_dir():
            self.skipTest("no stav/skills/ yet (the sync PR adds it)")
        folders = [p for p in SKILLS.iterdir() if p.is_dir()]
        self.assertTrue(folders)
        for folder in folders:
            with self.subTest(skill=folder.name):
                skill_md = folder / "SKILL.md"
                self.assertTrue(skill_md.is_file())
                fields = _frontmatter(skill_md.read_text(encoding="utf-8"))
                self.assertEqual(fields.get("name"), folder.name)
                self.assertTrue(fields.get("description"))

    def test_package_data_carries_the_skills(self) -> None:
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('"skills/*/SKILL.md"', pyproject)


if __name__ == "__main__":
    unittest.main()
