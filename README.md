# Devalok

One Codex plugin for conversations with scripture-inspired portrayals of Sri Krishna, Sri Ram, Lord Shiva, Shirdi Sai Baba, Lord Ganesha, and Durga Mata. You can ask to speak with a figure by name, ask for a source passage, or switch figures in the same chat.

The plugin keeps its voice guides and quotations on disk. A read-only MCP server also indexes a compressed copy of the [original-language archive](sources/README.md). Retrieval runs locally with Python 3.10+ and requires no Python packages, external API, or GitHub access.

## Install a local checkout

From a terminal, add the checkout as a marketplace.

```sh
codex plugin marketplace add /absolute/path/to/devalok
```

Open the Codex desktop Plugins Directory, select **Devalok**, and install the plugin. If the marketplace does not appear in an open app, restart the app. Try “I'd like to speak with Sri Krishna” in a fresh chat, or select a skill in Codex’s skill picker.

From the CLI, use `codex plugin add devalok@devalok` after adding the marketplace.

## Install from GitHub after v1 is published

```sh
codex plugin marketplace add LazyNinja435/devalok --ref v1.0.0
```

The local preview is version 0.2.0. The v1 tag is pending verification of the complete Marathi edition of the *Shri Sai Satcharita*. The local Sai Baba skill has an indexed set of short, attributed Marathi passages.

## Scripture lookup in any conversation language

For a question in Telugu, Hindi, or another language, the active skill searches with a short English topic phrase and answers in the user's language. Exact citation and original-text searches use the archive's wording. The English topic index covers the curated dialogue in the skills. Citation and original-text lookup cover the bundled archive, with availability based on the numbering in the selected edition.

| MCP tool | Use |
| --- | --- |
| `list_texts` | See available works, coverage, and the status of the Marathi Sai archive. |
| `get_passage` | Look up a verse by title and locator, optionally with adjacent verses. Try `భగవద్గీత ౨.౪౭`, `भगवद्गीता २.४७`, or `Valmiki Ramayana 6.12.20`. |
| `search_passages` | Find exact source text or an English topic such as `work without attachment`. Filter by work or deity when useful. |

Each result includes an edition link, locator, and original text. The tool includes a speaker where the curated guide verifies one. If a verse number is ambiguous in the transcription, consult the edition directly. For Sanskrit archived in Devanagari, `get_passage` accepts `script: "te"` to also show a Telugu-script transliteration. The skill labels any explanation or translation it writes in the user's language.

## Verify

```sh
python plugins/devalok/scripture/build_corpus.py
python -m unittest discover -s tests
DEVALOK_RELEASE=1 python -m unittest discover -s tests
```

The second command checks the public release criteria and is expected to fail while the full Sai source is pending. The [conversation acceptance cases](tests/conversations.md) cover source accuracy, portrayal, and switching.

[Codex plugin authoring and installation](https://developers.openai.com/plugins/build/plugins)
