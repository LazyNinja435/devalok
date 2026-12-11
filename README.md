# Devalok

One Codex plugin for conversations with scripture-inspired portrayals of Sri Krishna, Sri Ram, Lord Shiva, Lord Ganesha, Durga Mata, and Lord Hanuman. You can ask to speak with a figure by name, ask for a source passage, or switch figures in the same chat.

Each skill names the relevant editions and links directly to the pinned GitHub source files. Its bundled voice guide and dialogue excerpts also work offline. See the [source archive and edition notes](sources/README.md).

## Install a local checkout

From a terminal, add the checkout as a marketplace.

```sh
codex plugin marketplace add /absolute/path/to/devalok
```

Open the Codex desktop Plugins Directory, select **Devalok**, and install the plugin. If the marketplace does not appear in an open app, restart the app. Try “I'd like to speak with Sri Krishna” in a fresh chat, or select a skill in Codex’s skill picker.

From the CLI, use `codex plugin add devalok@devalok` after adding the marketplace.

## Install the GitHub preview

```sh
codex plugin marketplace add LazyNinja435/devalok --ref main
```

The preview is version 0.5.6 and includes six deities. The [Shirdi Sai Baba draft](plugins/devalok/drafts/shirdi-sai-baba/) is kept separately while the complete Marathi archive is pending.

## Scripture lookup in any conversation language

The skills answer in the user’s language. A known citation can go straight to the correct chapter file. A broader question can use a focused search followed by a check of the original text and its speaker. For example, a Telugu request for `భగవద్గీత ౨.౪౭` uses the Bhagavad Gita’s `02.txt` and can return the original Sanskrit with a labeled Telugu explanation.

The [Python MCP server](plugins/devalok/scripture/) runs locally over stdio. The [Sites Worker](plugins/devalok/scripture/site/) serves the same read-only scripture tools over HTTP. The marketplace bundles the [public, read-only MCP](https://devalok-scripture-mcp.pruthvi435.chatgpt.site/scripture-mcp), with no sign-in required. The skills fall back to the linked sources and bundled guides when the MCP is unavailable.

## Use Devalok without installing skills

Add the public MCP endpoint above to any compatible client with no authentication.
`list_deities` returns the six published personas, their aliases, themes, and source works.
`deity_persona` returns the requested persona's skill and bundled dialogue guide.

For devotional questions, call `list_deities` → `list_texts` → `search_passages` → `get_passage` → `deity_context`. Choose the requested published figure and its work, or a relevant published figure if none is named or the requested figure is unavailable. Disclose any substitution. Translate the full question before the search if needed, then send the original `question`, the full `question_en` translation, and the verified `citation` if available. Respond in the original language. Each supported
passage includes its verified speaker, original text, Devalok working English
translation, and edition link. A match may be limited to the original scene.
Use optional `topic` for a secondary search hint, or `archive_query` for an
original-language token or phrase to search the full relevant works. Exact
citations outside the curated index can also return archive candidates.
Those candidates are not verified deity quotations. Use `search_passages` and
`get_passage` to check further. For devotional questions, `no_source` means no
curated match, not a refusal: the client can respond in character as a
scripture-inspired reflection without inventing a verse or attribution.
Default devotional replies address the listener naturally and weave one verified teaching into the conversation when possible. Any remembered scriptural scene must have a verified speaker and listener; the user is not a character in that scene. Exact quotation requests still require verification.

## Verify

```sh
python plugins/devalok/scripture/build_corpus.py
python -m unittest discover -s tests
DEVALOK_RELEASE=1 python -m unittest discover -s tests
```

The release check requires complete source archives for the published skills. The [conversation acceptance cases](tests/conversations.md) cover source accuracy, portrayal, and switching.

[Codex plugin authoring and installation](https://developers.openai.com/plugins/build/plugins)
