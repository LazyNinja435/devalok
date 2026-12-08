# Devalok

One Codex plugin for conversations with scripture-inspired portrayals of Sri Krishna, Sri Ram, Lord Shiva, Shirdi Sai Baba, Lord Ganesha, and Durga Mata. You can ask to speak with a figure by name, ask for a source passage, or switch figures in the same chat.

The plugin keeps its voice guides and quotations on disk. A conversation can use that material without fetching GitHub or opening a source site. The original-language archive is [documented separately](sources/README.md).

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

The local preview is version 0.1.0. The v1 tag is pending verification of the complete Marathi edition of the *Shri Sai Satcharita*. The local Sai Baba skill has an indexed set of short, attributed Marathi passages.

## Verify

```sh
python -m unittest discover -s tests
DEVALOK_RELEASE=1 python -m unittest discover -s tests
```

The second command checks the public release criteria and is expected to fail while the full Sai source is pending. The [conversation acceptance cases](tests/conversations.md) cover source accuracy, portrayal, and switching.

[Codex plugin authoring and installation](https://developers.openai.com/plugins/build/plugins)
