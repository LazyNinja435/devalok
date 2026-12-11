import json
import subprocess
import sys
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/devalok"
SERVER = PLUGIN / "scripture"


class ScriptureMcpTest(unittest.TestCase):
    def test_bundle_matches_the_archive(self):
        editions = json.loads((ROOT / "sources/editions.json").read_text())
        expected = {"editions.json"} | {
            item["path"] for edition in editions.values() for item in edition["files"]
        }
        with ZipFile(SERVER / "corpus.zip") as bundle:
            self.assertCountEqual(bundle.namelist(), expected)
            for name in expected:
                self.assertEqual(bundle.read(name), (ROOT / "sources" / name).read_bytes())

    def test_personas_are_discoverable_and_use_the_published_skills(self):
        calls = [
            ("list_deities", {}),
            ("deity_persona", {"deity": "కృష్ణా"}),
            ("deity_persona", {"deity": "Bajrangbali"}),
            ("deity_persona", {"deity": "Shirdi Sai Baba"}),
            ("deity_persona", {"deity": "../lord-shiva"}),
            ("search_passages", {"query": "rama", "deity": "lord-hanuman"}),
        ]
        messages = [
            dict(jsonrpc="2.0", id=i, method="tools/call", params={"name": name, "arguments": args})
            for i, (name, args) in enumerate(calls)
        ]
        result = subprocess.run([sys.executable, str(SERVER / "server.py")],
            input="".join(json.dumps(m) + "\n" for m in messages),
            capture_output=True, text=True, check=True, timeout=20)
        roster, krishna, hanuman, draft, invalid, scoped = [
            json.loads(line)["result"] for line in result.stdout.splitlines()
        ]
        ids = {d["id"] for d in roster["structuredContent"]["deities"]}
        self.assertEqual(ids, {p.parent.name for p in (PLUGIN / "skills").glob("*/SKILL.md")})
        self.assertNotIn("skill_markdown", roster["structuredContent"]["deities"][0])
        for deity, result in (("sri-krishna", krishna), ("lord-hanuman", hanuman)):
            persona = result["structuredContent"]
            self.assertEqual(persona["id"], deity)
            self.assertEqual(persona["skill_markdown"], (PLUGIN / "skills" / deity / "SKILL.md").read_text())
            self.assertEqual(persona["dialogue_markdown"],
                             (PLUGIN / "skills" / deity / "references/dialogue.md").read_text())
        self.assertTrue(draft["isError"])
        self.assertTrue(invalid["isError"])
        self.assertFalse(scoped.get("isError", False))

    def test_context_requires_matching_speaker_and_translation(self):
        questions = [
            ("Mahadev", "How do I learn to be more patient?", "Shiva", "13.20"),
            ("Shiva", "What is anger?", "Shiva", "14.14"),
            ("Shiva", "how do I configure a printer?", None, None),
            ("Krishna", "How can I stop worrying about the outcome?", "Krishna", "2.47"),
            ("Krishna", "Why do some people suffer more than others?", "Krishna", "6.32"),
            ("Rama", "How do I keep a promise?", "Rama", "2.18.33"),
            ("Hanuman", "How can I reassure someone?", "Hanuman", "5.28.19"),
            ("Ganapati", "How do I begin learning?", "Gajānana", "2.138.6"),
            ("Durga", "How can I find courage?", "Devī", "90.3"),
            ("Durga", "How do I learn to love someone unconditionally like you love us?", "Devī", "93.10"),
            ("Shiva", "What does Bhagavad Gita 2.47 say?", None, None),
            ("Shiva", "Shiva Gita 13.2", None, None),
            ("Shiva", "Shiva Gita 13.23", "Shiva", "13.23"),
        ]
        calls = [dict(jsonrpc="2.0", id=i, method="tools/call",
                      params={"name": "deity_context", "arguments": {"deity": deity, "question": question}})
                 for i, (deity, question, _, _) in enumerate(questions)]
        p = subprocess.run([sys.executable, str(SERVER / "server.py")],
                           input="".join(json.dumps(c) + "\n" for c in calls),
                           capture_output=True, text=True, check=True, timeout=20)
        for line, (_, question, speaker, locator) in zip(p.stdout.splitlines(), questions, strict=True):
            with self.subTest(question=question):
                ctx = json.loads(line)["result"]["structuredContent"]
                self.assertEqual(ctx["status"], "ok" if speaker else "no_source")
                if "unconditionally" in question:
                    self.assertIn("My child", ctx["persona"]["voice"])
                    self.assertIn("never guess a name or gender", ctx["guidance"])
                if not speaker:
                    self.assertEqual(ctx["passages"], [])
                    continue
                self.assertIn(locator, [p["locator"] for p in ctx["passages"]])
                if locator == "6.32":
                    first = ctx["passages"][0]
                    self.assertEqual(first["locator"], "6.32")
                    self.assertIn("two flowers", first["reflection_hint"])
                    self.assertIn("not a Gita metaphor", first["reflection_hint"])
                    self.assertIn("Weave one verified verse into the dialogue", ctx["guidance"])

                for passage in ctx["passages"]:
                    self.assertEqual(passage["speaker"], speaker)
                    self.assertTrue(passage["translation"])
                    self.assertEqual(passage["translation_language"], "en")
                    self.assertTrue(passage["source_url"].startswith("https://"))

    def test_archive_candidates_stay_separate_from_verified_words(self):
        calls = [
            {"deity": "Krishna", "question": "Bhagavad Gita 2.1"},
            {"deity": "Krishna", "question": "A thought on the nature of sorrow", "archive_query": "दुःख"},
            {"deity": "Shiva", "question": "Bhagavad Gita 2.1"},
        ]
        result = subprocess.run([sys.executable, str(SERVER / "server.py")],
            input="".join(json.dumps(dict(jsonrpc="2.0", id=i, method="tools/call",
                params={"name": "deity_context", "arguments": args})) + "\n" for i, args in enumerate(calls)),
            capture_output=True, text=True, check=True, timeout=20)
        exact, search, wrong_deity = [json.loads(line)["result"]["structuredContent"] for line in result.stdout.splitlines()]
        self.assertEqual(exact["status"], "no_source")
        self.assertEqual(exact["passages"], [])
        self.assertEqual(exact["archive_candidates"][0]["locator"], "2.1")
        self.assertIsNone(exact["archive_candidates"][0]["speaker"])
        self.assertTrue(search["archive_candidates"])
        self.assertTrue(all(p["work"] in search["source_works"] for p in search["archive_candidates"]))
        self.assertEqual(wrong_deity["archive_candidates"], [])
        self.assertIn("still answer a devotional question in character", exact["guidance"])

    def test_multilingual_workflow_and_verified_citation(self):
        question_en = "What is the purpose of life if we are all going to die, and some die very early?"
        calls = [
            ("list_deities", {}), ("list_texts", {}),
            ("search_passages", {"deity": "Shiva", "work": "Shiva Gita", "query": question_en}),
            ("get_passage", {"citation": "Shiva Gita 14.7"}),
            ("deity_context", {"deity": "Shiva", "question": "జీవితం యొక్క ఉద్దేశం ఏమిటి?", "question_en": question_en, "citation": "Shiva Gita 14.7"}),
            ("deity_context", {"deity": "Shiva", "question": "jeevitham yokka uddesam emiti?", "question_en": question_en}),
            ("deity_context", {"deity": "Durga", "question": "how to learn to love someone unconditionally like you love us?", "topic": "unconditional love and devotion"}),
            ("deity_context", {"deity": "Shiva", "question": "On life", "citation": "Bhagavad Gita 2.47"}),
        ]
        result = subprocess.run([sys.executable, str(SERVER / "server.py")],
            input="".join(json.dumps(dict(jsonrpc="2.0", id=i, method="tools/call",
                params={"name": name, "arguments": args})) + "\n" for i, (name, args) in enumerate(calls)),
            capture_output=True, text=True, check=True, timeout=20)
        roster, texts, search, lookup, context, romanized, durga, wrong = [
            json.loads(line)["result"]["structuredContent"] for line in result.stdout.splitlines()]
        self.assertEqual(len(roster["deities"]), 6)
        for reply in (search, lookup, context, romanized):
            self.assertEqual(reply["passages"][0]["locator"], "14.7")
            self.assertEqual(reply["passages"][0]["speaker"], "Shiva")
        self.assertIn("Related scene only", durga["passages"][0]["reflection_hint"])
        self.assertEqual(durga["passages"][0]["locator"], "93.10")
        self.assertNotIn("92.8", [p["locator"] for p in durga["passages"]])
        self.assertEqual(wrong["status"], "no_source")
        self.assertEqual(wrong["archive_candidates"], [])

    def test_stdio_tools(self):
        calls = [
            ("list_texts", {}),
            ("get_passage", {"citation": "భగవద్గీత ౨.౪౭", "context": 1, "script": "te"}),
            ("search_passages", {"query": "work without attachment to results", "deity": "కృష్ణుడు"}),
            ("search_passages", {"query": "कर्मण्येवाधिकारस्ते", "work": "भगवद्गीता"}),
            ("get_passage", {"citation": "Valmiki Ramayana 6.12.20"}),
            ("get_passage", {"citation": "Bhagavata Purana 10.65.2"}),
            ("get_passage", {"citation": "Shiva Gita 13.20"}),
            ("get_passage", {"citation": "Ganesha Gita 1.16"}),
            ("get_passage", {"citation": "Devi Mahatmya 10.3"}),
            ("get_passage", {"citation": "Shri Sai Satcharita 2.68"}),
            ("get_passage", {"citation": "Shri Sai Satcharita 40.1"}),
            ("get_passage", {"citation": "Bhagavad Gita 2.1"}),
            ("get_passage", {"citation": "Bhagavad Gita 2.998"}),
            ("get_passage", {"citation": "भगवद गीता २.२"}),
            ("get_passage", {"citation": "భాగవతం ౧౦.౭.౧"}),
            ("get_passage", {"citation": "Bhagavad Gita 18.63"}),
            ("get_passage", {"citation": "Ganesha Purana 1.35.1"}),
        ]
        messages = [
            dict(jsonrpc="2.0", id=0, method="initialize", params={
                "protocolVersion": "2025-11-25", "capabilities": {},
                "clientInfo": {"name": "tests", "version": "1"},
            }),
            dict(jsonrpc="2.0", method="notifications/initialized"),
            dict(jsonrpc="2.0", id=1, method="tools/list"),
        ]
        messages.extend(
            dict(jsonrpc="2.0", id=i, method="tools/call", params={"name": name, "arguments": args})
            for i, (name, args) in enumerate(calls, 2)
        )
        process = subprocess.run(
            [sys.executable, str(SERVER / "server.py")], cwd="/",
            input="".join(json.dumps(msg) + "\n" for msg in messages),
            text=True, capture_output=True, check=True, timeout=20,
        )
        responses = {item["id"]: item["result"] for line in process.stdout.splitlines()
                     if (item := json.loads(line))}
        self.assertEqual(responses[0]["protocolVersion"], "2025-11-25")
        self.assertEqual({tool["name"] for tool in responses[1]["tools"]},
                         {"list_texts", "search_passages", "get_passage", "list_deities", "deity_persona", "deity_context"})
        results = [responses[i]["structuredContent"] for i in range(2, 2 + len(calls))]
        self.assertEqual(len(results[0]["texts"]), 7)
        self.assertEqual([p["locator"] for p in results[1]["passages"]], ["2.46", "2.47", "2.48"])
        verse = results[1]["passages"][1]
        self.assertIn("कर्मण्येवाधिकारस्ते", verse["text"])
        self.assertIn("కర్మణ్యేవాధికారస్తే", verse["transliteration"])
        self.assertEqual(verse["speaker"], "Krishna")
        self.assertIn("oldid=408369", verse["source_url"])
        for result in results[2:4]:
            self.assertEqual(result["passages"][0]["locator"], "2.47")
        for result, expected in zip(results[4:10], [
            "sakṛd eva prapannāya", "परिष्वक्तश्चिरोत्कण्ठैर्गोपैर्गोपीभिरेव",
            "सेवाभिः परितोष्यैनं", "ध्यायन्तः परमं ब्रह्म",
            "एकैवाहं जगत्यत्र", "मी तों केवळ भिकारी",
        ]):
            self.assertIn(expected, result["passages"][0]["text"])
        self.assertTrue(results[9]["passages"][0]["excerpt"])
        self.assertEqual(results[10]["status"], "archive_pending")
        self.assertIsNone(results[11]["passages"][0]["speaker"])
        self.assertEqual(results[12]["status"], "not_found")
        self.assertIn("कुतस्त्वा कश्मलमिदं", results[13]["passages"][0]["text"])
        self.assertIn("येन येनावतारेण", results[14]["passages"][0]["text"])
        self.assertTrue(results[15]["passages"][0]["text"].startswith("इति ते ज्ञानमाख्यातं"))
        self.assertTrue(results[16]["passages"][0]["text"].startswith("देवर्षौ तु गते तस्मिन्"))


if __name__ == "__main__":
    unittest.main()
