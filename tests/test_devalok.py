import hashlib
import json
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/devalok"
SOURCES = ROOT / "sources"

SKILLS = {
    "sri-krishna", "sri-ram", "lord-shiva", "lord-ganesha", "durga-mata", "lord-hanuman"
}


class DevalokPackageTest(unittest.TestCase):
    def test_marketplace_resolves_to_skills_and_public_mcp(self):
        catalog = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
        plugin, = catalog["plugins"]
        self.assertEqual((ROOT / plugin["source"]["path"]).resolve(), PLUGIN)
        manifest = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(plugin["name"], manifest["name"])
        self.assertEqual((PLUGIN / manifest["skills"]).resolve(), PLUGIN / "skills")
        self.assertEqual(manifest["mcpServers"], "./.mcp.json")
        portable = json.loads((PLUGIN / "mcp.json").read_text())["mcpServers"]["devalok_scripture"]
        codex = json.loads((PLUGIN / manifest["mcpServers"]).read_text())["mcpServers"]["devalok_scripture"]
        self.assertEqual(portable["type"], "streamable-http")
        self.assertEqual(portable["extensions"]["com.openai"]["auth"]["type"], "none")
        self.assertEqual(portable["url"], codex["url"])
        self.assertTrue(portable["url"].endswith("/scripture-mcp"))

    def test_each_skill_can_read_an_offline_voice_guide(self):
        entries = {path.parent.name: path for path in PLUGIN.glob("skills/*/SKILL.md")}
        self.assertEqual(entries.keys(), SKILLS)
        for name, skill in entries.items():
            with self.subTest(name=name):
                self.assertIn(f"name: {name}\n", skill.read_text())
                self.assertIn("references/dialogue.md", skill.read_text())
                self.assertTrue((skill.parent / "references/dialogue.md").is_file())


    def test_skills_link_to_their_pinned_sources(self):
        paths = {
            "sri-krishna": ("bhagavad-gita", "bhagavata-purana-book-10"),
            "sri-ram": ("valmiki-ramayana",),
            "lord-hanuman": ("valmiki-ramayana",),
            "lord-shiva": ("shiva-gita",),
            "lord-ganesha": ("ganesha-purana",),
            "durga-mata": ("devi-mahatmya",),
        }
        for skill, works in paths.items():
            with self.subTest(skill=skill):
                instructions = (PLUGIN / "skills" / skill / "SKILL.md").read_text()
                for work in works:
                    self.assertRegex(
                        instructions,
                        rf"https://github\.com/LazyNinja435/devalok/tree/[a-f0-9]{{40}}/sources/{work}\)",
                    )
                for field in ("devalok_scripture", "get_passage", "search_passages", "list_texts", "bundled dialogue guide"):
                    self.assertIn(field, instructions)
        sai = (PLUGIN / "drafts/shirdi-sai-baba/SKILL.md").read_text()
        self.assertIn("github.com/LazyNinja435/devalok/blob/", sai)
        self.assertIn("sai.org.in/en/sai-satcharitra/sai-satcharitra-marathi", sai)
        self.assertNotIn("search_passages", sai)


class SourceTest(unittest.TestCase):
    def setUp(self):
        self.editions = json.loads((SOURCES / "editions.json").read_text())

    def test_source_inventory_and_snapshot_integrity(self):
        listed = set()
        for work, edition in self.editions.items():
            with self.subTest(work=work):
                units = []
                for entry in edition["files"]:
                    path = SOURCES / entry["path"]
                    self.assertEqual(path.parent, SOURCES / work)
                    listed.add(path)
                    units.extend(entry["units"])
                    data = path.read_bytes()
                    self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
                    self.assertTrue(entry["upstream"].startswith("https://"))
                    self.assertTrue(data.decode("utf-8").strip())
                if units:
                    self.assertCountEqual(units, edition["expected_units"])
                    self.assertTrue(edition["license"].startswith("https://"))
                    self.assertTrue(edition["credit"])
                else:
                    self.assertTrue(edition["blocker"])
        self.assertEqual(listed, set(SOURCES.glob("*/*.txt")))

    def test_indexed_quotes_match_archived_text(self):
        files = {entry["path"]: entry for edition in self.editions.values() for entry in edition["files"]}
        for path in [*(PLUGIN / "skills").iterdir(), PLUGIN / "drafts/shirdi-sai-baba"]:
            name = path.name
            guide = (path / "references/dialogue.md").read_text()
            passages = re.split(r"(?m)^### ", guide)[1:]
            self.assertGreaterEqual(len(passages), 3, name)
            for passage in passages:
                with self.subTest(skill=name, topic=passage.splitlines()[0]):
                    for field in ("Speaker", "Location", "Context"):
                        self.assertIn(f"**{field}**", passage)
                    lines = re.findall(r"(?m)^> (.+)$", passage)
                    self.assertTrue(lines)
                    archive = re.search(r"\*\*Archive file\*\* `([^`]+)`", passage)
                    if archive:
                        entry = files[archive[1]]
                        self.assertIn("\n".join(lines), (SOURCES / archive[1]).read_text())
                        self.assertIn(entry["upstream"], passage)
                    else:
                        self.assertEqual(name, "shirdi-sai-baba")
                        self.assertIn("**Witness**", passage)

    @unittest.skipUnless(os.environ.get("DEVALOK_RELEASE") == "1", "public release gate")
    def test_public_release_has_all_required_archives(self):
        expected = {
            "bhagavad-gita", "bhagavata-purana-book-10", "valmiki-ramayana",
            "shiva-gita", "ganesha-purana", "devi-mahatmya",
        }
        for work in expected:
            edition = self.editions[work]
            with self.subTest(work=work):
                self.assertTrue(edition["files"] and edition["license"], edition.get("blocker", work))


if __name__ == "__main__":
    unittest.main()
