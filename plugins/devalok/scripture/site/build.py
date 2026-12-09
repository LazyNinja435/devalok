"""Build the Sites Worker from the existing Devalok corpus and tool schemas."""

import base64
import gzip
import json
import sys
import unicodedata
from pathlib import Path

SCRIPTURE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTURE))

from corpus import ALIASES, DEITIES, DEITY_ALIASES, WORKS, Corpus, devanagari_to_telugu
from server import TOOLS


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def build(dist):
    site = Path(__file__).resolve().parent
    corpus = Corpus(SCRIPTURE)
    sources = {}
    works = {work: {} for work in corpus.editions}
    for (work, locator), verses in corpus.entries.items():
        if len(verses) != 1:
            works[work][".".join(map(str, locator))] = None
            continue
        verse = verses[0]
        source_id = sources.setdefault((verse.url, verse.archive_file), len(sources))
        ref = (work, locator)
        annotation = corpus.annotations.get(ref)
        row = [verse.text, source_id, corpus.search_text[ref]]
        if annotation:
            row.extend((annotation[1], annotation[2]))
        works[work][".".join(map(str, locator))] = row

    # Keep the Worker small and load only the works each request needs.
    chunks = {
        work: base64.b64encode(gzip.compress(compact(rows).encode(), mtime=0)).decode()
        for work, rows in works.items()
    }
    translations = {
        chr(cp): devanagari_to_telugu(chr(cp))
        for cp in range(0x900, 0x980)
        if devanagari_to_telugu(chr(cp)) != chr(cp)
    }
    folds = {}
    digits = {}
    combining = []
    for cp in range(sys.maxunicode + 1):
        char = chr(cp)
        if char.casefold() != char.lower():
            folds[char] = char.casefold()
        if char.isdecimal() and not char.isascii():
            digits[char] = str(unicodedata.decimal(char))
        if unicodedata.combining(char):
            combining.append(char)

    module_data = {
        "tools": TOOLS,
        "texts": corpus.list_texts(),
        "deityCatalog": corpus.list_deities(),
        "grounded": corpus.grounded_catalog(),
        "workAliases": {work: list(aliases) for work, aliases in WORKS.items()},
        "translationsByWork": {work: {".".join(map(str, locator)): value
                                       for (name, locator), value in corpus.translations.items() if name == work}
                               for work in works},
        "personas": {row["id"]: corpus.deity_persona(row["id"]) for row in corpus.list_deities()["deities"]},
        "credits": {work: edition["credit"] for work, edition in corpus.editions.items()},
        "aliases": ALIASES,
        "deityAliases": DEITY_ALIASES,
        "scopes": {name: scope for name, (_, scope) in DEITIES.items()},
        "sources": list(sources),
        "chunks": chunks,
        "translations": translations,
        "folds": folds,
        "digits": digits,
        "combining": "".join(combining),
    }
    worker = dist / "server" / "index.js"
    worker.parent.mkdir(parents=True, exist_ok=True)
    source = (site / "worker.mjs").read_text(encoding="utf-8")
    worker.write_text(f"const data = {compact(module_data)};\n{source}", encoding="utf-8")
    manifest = dist.parent / ".openai" / "hosting.json"
    if manifest.is_file():
        target = dist / ".openai" / "hosting.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(manifest.read_bytes())


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else Path(__file__).resolve().parent / "dist")
