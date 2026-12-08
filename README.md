# Devalok

One Codex plugin for conversations with scripture-inspired portrayals of Sri Krishna, Sri Ram, Lord Shiva, Shirdi Sai Baba, Lord Ganesha, Durga Mata, and Lord Hanuman. You can ask to speak with a figure by name, ask for a source passage, or switch figures in the same chat.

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

The preview is version 0.4.0. The Sai Baba skill bundles short, attributed Marathi passages and links to the Shirdi trust’s chapter index while the full Marathi archive is pending.

## Scripture lookup in any conversation language

The skills answer in the user’s language. A known citation can go straight to the correct chapter file. A broader question can use a focused search followed by a check of the original text and its speaker. For example, a Telugu request for `భగవద్గీత ౨.౪౭` uses the Bhagavad Gita’s `02.txt` and can return the original Sanskrit with a labeled Telugu explanation.

The [local MCP prototype](plugins/devalok/scripture/) remains in the repository for development. The marketplace preview uses the linked sources and bundled guides.

## Verify

```sh
python plugins/devalok/scripture/build_corpus.py
python -m unittest discover -s tests
DEVALOK_RELEASE=1 python -m unittest discover -s tests
```

The second command checks the public release criteria and is expected to fail while the full Sai source is pending. The [conversation acceptance cases](tests/conversations.md) cover source accuracy, portrayal, and switching.

[Codex plugin authoring and installation](https://developers.openai.com/plugins/build/plugins)
