"""Edition-aware indexing and English topic search for the bundled corpus."""

import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

WORKS = {
    "bhagavad-gita": ("Bhagavad Gita", "Bhagavadgita", "Gita", "భగవద్గీత", "భగవద్గీతా", "భగవత్ గీత", "भगवद्गीता", "भगवद गीता", "भगवत गीता"),
    "bhagavata-purana-book-10": ("Bhagavata Purana", "Bhagavatam", "Srimad Bhagavatam", "భాగవతం", "శ్రీమద్భాగవతం", "भागवतपुराण"),
    "valmiki-ramayana": ("Valmiki Ramayana", "Ramayana", "వాల్మీకి రామాయణం", "రామాయణం", "रामायण"),
    "shiva-gita": ("Shiva Gita", "Siva Gita", "శివగీత", "శివ గీత", "शिवगीता"),
    "ganesha-purana": ("Ganesha Purana", "Ganesh Purana", "గణేశ పురాణం", "గణేశపురాణం", "गणेशपुराण"),
    "ganesha-gita": ("Ganesha Gita", "Ganesh Gita", "గణేశ గీత", "గణేశగీత", "गणेशगीता"),
    "devi-mahatmya": ("Devi Mahatmya", "Durga Saptashati", "దేవీ మాహాత్మ్యం", "దుర్గా సప్తశతి", "देवीमाहात्म्य"),
    "markandeya-purana": ("Markandeya Purana", "మార్కండేయ పురాణం", "मार्कण्डेयपुराण"),
    "shri-sai-satcharita": ("Shri Sai Satcharita", "Sai Satcharitra", "Sai Satcharita", "సాయి సచ్చరిత్ర", "శ్రీ సాయి సచ్చరిత్ర", "श्री साईसच्चरित"),
}
DEITIES = {
    "sri-krishna": ("Krishna|Sri Krishna|Shri Krishna|Kanha|కృష్ణ|కృష్ణుడు|కృష్ణా|శ్రీకృష్ణుడు|कृष्ण", ("bhagavad-gita", "bhagavata-purana-book-10")),
    "sri-ram": ("Rama|Ram|Sri Ram|Sri Rama|Shri Ram|Lord Rama|రాముడు|శ్రీరాముడు|राम", ("valmiki-ramayana",)),
    "lord-shiva": ("Shiva|Lord Shiva|Mahadev|Shankar|శివుడు|శివా|మహాదేవుడు|शिव", ("shiva-gita",)),
    "lord-ganesha": ("Ganesha|Lord Ganesha|Ganesh|Ganapati|Vinayaka|గణేశుడు|వినాయకుడు|गणेश", ("ganesha-purana",)),
    "durga-mata": ("Durga|Durga Mata|Durga Maa|Maa Durga|Chandika|माँ दुर्गा|దుర్గాదేవి|దుర్గమ్మ|दुर्गा", ("devi-mahatmya",)),
    "lord-hanuman": ("Hanuman|Lord Hanuman|Bajrangbali|Anjaneya|Maruti|హనుమంతుడు|ఆంజనేయుడు|हनुमान|बजरंगबली", ("valmiki-ramayana",)),
    "shirdi-sai-baba": ("Sai Baba|Shirdi Sai Baba|సాయిబాబా|షిర్డీ సాయి|साई बाबा", ("shri-sai-satcharita",)),
}
DIGITS = r"\d(?:\d| (?=\d))*"
VERSE = re.compile(rf"(?:^|[\s।॥])({DIGITS})(?:\s*[.\-]\s*({DIGITS}))?(?:\s*[.]\s*({DIGITS}))?\s*[।॥]*$")
COLOPHON = re.compile(r"^(?:\(\d+\)\s*)?(?:ॐ\s*तत्सदिति|इति.*(?:पुराण|ध्याय|घ्याय|संहितायां))")
SPEAKER = re.compile(r"^[^।॥]{1,38}(?:उवाच|ोवाच|नुवाच|ऊचुः|ऊचु)[\s।॥:–-]*$")
RAMAYANA_VERSE = re.compile(r"^\[(\d+\.\d+\.\d+)\]\n(.+?)(?=\n\n\[|\Z)", re.M | re.S)


def key(text):
    """Fold Latin accents and decimal digits while retaining Indic vowel marks."""
    output = []
    latin = False
    for char in unicodedata.normalize("NFD", text.casefold()):
        if not unicodedata.combining(char):
            latin = "LATIN" in unicodedata.name(char, "")
        elif latin:
            continue
        output.append(str(unicodedata.decimal(char)) if char.isdecimal() else char)
    return " ".join(unicodedata.normalize("NFC", "".join(output)).split())


def title_key(text):
    return key(text).replace("-", " ")


ALIASES = {title_key(alias): work for work, aliases in WORKS.items()
           for alias in (work, *aliases)}
DEITY_ALIASES = {title_key(alias): name for name, (aliases, _) in DEITIES.items()
                 for alias in (name, *aliases.split("|"))}
# Only these reviewed, published skills are exposed as personas.
PERSONAS = {
    "sri-krishna": ("Sri Krishna", ("duty", "uncertainty about outcomes", "equanimity", "discernment")),
    "sri-ram": ("Sri Ram", ("integrity", "keeping promises", "responsibility", "protecting others")),
    "lord-shiva": ("Lord Shiva", ("patience", "self-knowledge", "detachment", "inner stillness")),
    "lord-ganesha": ("Lord Ganesha", ("new beginnings", "learning", "obstacles", "steady effort")),
    "durga-mata": ("Durga Mata", ("courage", "self-compassion", "boundaries", "protection")),
    "lord-hanuman": ("Lord Hanuman", ("service", "devotion", "humility", "strength and reassurance")),
}
LOOKUP_WORKFLOW = (
    "Devotional lookup order: 1 list_deities; 2 list_texts; choose the requested published deity "
    "and one of its works, or use the question to select an appropriate published deity and work. "
    "If a requested deity is unavailable, say so briefly and identify the substitute portrayal; "
    "do not imply the deity is literally absent, busy, or speaking. "
    "Translate the whole question into English for retrieval when needed, including romanized "
    "non-English questions; keep the original wording. "
    "3 search_passages within the chosen work and deity using the English question or a meaningful "
    "search phrase; retry with a more specific phrase or original-language term if needed. "
    "4 get_passage for the best relevant candidate to check wording and speaker. "
    "5 call deity_context with the selected deity, original question, full question_en translation "
    "when needed, and the verified citation if available. Do not fabricate a citation for the lookup. "
    "Then respond in the user's language following the returned portrayal guidance. "
    "For a factual lookup use the relevant scripture tools without switching to a portrayal."
)
PERSONA_GUIDANCE = (
    LOOKUP_WORKFLOW + " "
    "On the first devotional reply only, briefly identify it as a scripture-inspired portrayal. "
    "For devotional guidance, answer the person directly in the deity's first-person voice and "
    "the user's language. Open naturally with a brief form of direct address suited to this deity "
    "and question. Use the user's preferred name only when already known from the conversation "
    "or trusted profile context; never guess a name or gender. Use a gendered form like 'my son' "
    "or 'my daughter' only if known and appropriate; otherwise use an ungendered form. Do not "
    "ask for or send personal details to the MCP just to choose a greeting. Vary or drop the "
    "salutation on follow-ups if repetition sounds stilted. Write two short, natural paragraphs. "
    "Use one simple image if it helps. "
    "No headings, bullet lists, verse-by-verse commentary, or labels like 'What the passage says'. "
    "Lead with the answer, not the source. Weave one verified verse into the dialogue where it "
    "belongs; put the linked reference beside the actual teaching, not at the end of unrelated "
    "advice. If the speaker and listener are verified, recall the scene naturally. For example, "
    "for Gita 6.32 Krishna can say: I asked Pārtha to see another's joy and sorrow as he would "
    "his own. This is a paraphrase; don't call the listener Pārtha or say the verse taught a later "
    "analogy. If the listener or scene is uncertain, paraphrase without inventing a setting. "
    "Use exact quotation marks only for verified wording. Do not list every retrieved verse. "
    "A reflection_hint is an "
    "optional modern illustration, never a quotation or a claim the verse uses that image. "
    "Default to zero citations rather than padding with weak or unverified verses. If asked for "
    "study notes, multiple verses, or an exact quote, use the format the user requests. "
    "On a weak or missing match, search the full relevant archive using search_passages "
    "with original-language keywords or get_passage with a candidate citation. Archive candidates "
    "with an unknown or different speaker are not verified words of the selected deity. If no "
    "supporting passage can be verified, still answer a devotional question in character as a "
    "scripture-inspired reflection, not a quotation, attribution, or claim of divine authority. "
    "Never invent a verse, citation, or promise. Do not blame anyone's suffering on presumed karma. "
    "For factual or quotation requests, report uncertainty rather than inventing an answer. Do not "
    "repeat the introductory framing on follow-ups."
)
CITATION = re.compile(r"^(.+?)\s+(\d+(?:\s*[.:]\s*\d+){1,2})(?:\s*[-–]\s*(\d+))?$")


def get_work(value):
    name = ALIASES.get(title_key(value))
    if name is None:
        raise ValueError(f"Unknown text: {value}. Use list_texts for edition identifiers.")
    return {"ganesha-gita": "ganesha-purana", "markandeya-purana": "devi-mahatmya"}.get(name, name)


def parse_citation(value):
    match = CITATION.fullmatch(key(value))
    if not match:
        raise ValueError("Give a title and a numbered citation, such as భగవద్గీత ౨.౪౭ or Ganesha Gita 1.16.")
    title, numbers, last = match.groups()
    work = get_work(title)
    alias = ALIASES[title_key(title)]
    location = tuple(int(n) for n in re.findall(r"\d+", numbers))
    if alias == "ganesha-gita" and len(location) == 2 and 1 <= location[0] <= 11:
        location = (2, 137 + location[0], location[1])
    if work == "devi-mahatmya" and alias != "markandeya-purana" and len(location) == 2:
        if 1 <= location[0] <= 13:
            location = (80 + location[0], location[1])
    size = 3 if work in ("bhagavata-purana-book-10", "valmiki-ramayana", "ganesha-purana") else 2
    if len(location) != size or any(n < 1 for n in location):
        raise ValueError(f"Use {size} positive citation numbers for {work}.")
    end = int(last) if last else location[-1]
    if not location[-1] <= end <= location[-1] + 9:
        raise ValueError("Request up to 10 consecutive verses in one chapter.")
    return work, location, end


def ganesha_chapters(lines, units):
    first, *rest = units
    part, chapter = map(int, first.split("."))
    starts = {chapter: 0}
    for offset, line in enumerate(lines):
        normalized = key(line)
        if found := re.match(r"^अध्याय(?:ः)?(?:\s|प्रारंभ)*(\d+)", normalized):
            starts[int(found[1])] = offset
        elif COLOPHON.match(line) and ("ध्याय" in line or "घ्याय" in line):
            # Cumulative Purana verse counts sometimes follow the chapter number in parentheses.
            ending = re.sub(r"\s*\(\s*\d+\s*\)\s*$", "", normalized)
            if numbers := re.findall(r"\d(?:[\d ]*\d)?", ending):
                number = int(numbers[-1].replace(" ", ""))
                starts.setdefault(number + 1, offset + 1)
    chapters = [int(unit.split(".")[1]) for unit in (first, *rest)]
    if first == "1.31":
        # Chapter 34 ends in an unnumbered colophon in this edition.
        starts[35] = next(i + 1 for i, line in enumerate(lines) if line.endswith("नाम चतुस्त्रिंशोऽध्यायः ।"))
    offsets = [starts.get(number) for number in chapters]
    if any(offset is None for offset in offsets) or offsets != sorted(set(offsets)):
        raise ValueError(f"Unresolved chapter boundaries in Ganesha Purana {first} through {units[-1]}")
    for index, number in enumerate(chapters):
        end = offsets[index + 1] if index + 1 < len(offsets) else len(lines)
        yield (part, number), lines[offsets[index]:end]


def indic_verses(lines, work, prefix):
    pending = []
    for line in lines:
        if not line:
            continue
        if (SPEAKER.match(line) or COLOPHON.match(line) or line.startswith(("अध्याय", "("))
                or ("ध्याय" in line and line.startswith(("अथ", "इति", "ॐ")))
                or re.match(r"^\d+\(\d+\)", key(line))):
            pending.clear()
            continue
        marker = VERSE.search(line)
        if not marker or (work in ("bhagavad-gita", "shiva-gita", "devi-mahatmya") and not line.endswith(("।", "॥"))):
            pending.append(line)
            continue
        numbers = tuple(int(item.replace(" ", "")) for item in marker.groups() if item)
        if work == "bhagavad-gita" and len(numbers) != 2:
            pending.clear()
            continue
        if work == "devi-mahatmya":
            if len(numbers) != 2 or not 81 <= numbers[0] <= 93:
                pending.clear()
                continue
            locator = numbers
        elif len(numbers) == 1:
            locator = (*prefix, numbers[0])
        elif numbers[:-1] == prefix or (len(numbers) == 2 and numbers[0] == prefix[-1]):
            locator = (*prefix, numbers[-1])
        else:
            pending.clear()
            continue
        pending.append(line)
        # Guard against returning prose or a string of unnumbered verses as one quotation.
        if numbers[-1] > 0 and len(pending) <= 8 and marker.start() > 0:
            yield locator, "\n".join(pending)
        pending.clear()


def read_verses(work, entry, text):
    if work == "valmiki-ramayana":
        for match in RAMAYANA_VERSE.finditer(text):
            yield tuple(map(int, match[1].split("."))), match[2].rstrip()
        return
    lines = text.splitlines()
    if work == "ganesha-purana":
        for prefix, chapter in ganesha_chapters(lines, entry["units"]):
            yield from indic_verses(chapter, work, prefix)
    else:
        chapter = int(entry["units"][0])
        prefix = (10, chapter) if work == "bhagavata-purana-book-10" else (chapter,)
        yield from indic_verses(lines, work, prefix)


def devanagari_to_telugu(text):
    # Sanskrit letters, vowel signs and digits shared by both Unicode blocks.
    ranges = ((0x901, 0x914), (0x915, 0x939), (0x93D, 0x94D), (0x960, 0x963), (0x966, 0x96F))
    table = {point: point + 0x300 for first, last in ranges for point in range(first, last + 1)
             if unicodedata.name(chr(point + 0x300), "").startswith("TELUGU")
             and point not in (0x93E, 0x93F, 0x940, 0x945, 0x946, 0x949, 0x94A, 0x94B)}
    # Telugu long e and long o have a different block layout from Devanagari.
    table.update({ord(a): ord(b) for a, b in zip("अआइईउऊऋऌएऐओऔािीृॄेैोौ", "అఆఇఈఉఊఋఌఏఐఓఔాిీృౄేైోౌ")})
    return text.translate(table)


@dataclass(frozen=True)
class Verse:
    text: str
    url: str
    archive_file: str | None
    excerpt: bool = False


class Corpus:
    def __init__(self, directory: Path):
        self.skills_dir = directory.parent / "skills"
        self.entries = defaultdict(list)
        self.annotations = {}
        with ZipFile(directory / "corpus.zip") as bundle:
            self.editions = json.loads(bundle.read("editions.json"))
            for work, edition in self.editions.items():
                for entry in edition["files"]:
                    for locator, text in read_verses(work, entry, bundle.read(entry["path"]).decode("utf-8")):
                        self.entries[work, locator].append(Verse(text, entry["upstream"], entry["path"]))
        self._load_topics(directory)
        self._load_grounded(directory)
        self.search_text = {ref: key(values[0].text) for ref, values in self.entries.items() if len(values) == 1}

    def _load_topics(self, directory):
        topics = json.loads((directory / "topics.json").read_text(encoding="utf-8"))
        for deity, annotations in topics.items():
            guide = directory.parent / "skills" / deity / "references" / "dialogue.md"
            if not guide.is_file():
                guide = directory.parent / "drafts" / deity / "references" / "dialogue.md"
            sections = re.split(r"(?m)^### ", guide.read_text(encoding="utf-8"))[1:]
            if len(sections) != len(annotations):
                raise ValueError(f"Topic rows and dialogue sections disagree for {deity}")
            for section, (citation, english) in zip(sections, annotations):
                work, locator, _ = parse_citation(citation)
                location = re.search(r"(?m)^- \*\*Location\*\* (.+)$", section)[1]
                source_number = ".".join(map(str, locator))
                if work == "shri-sai-satcharita":
                    source_number = f"chapter {locator[0]}, ovi {locator[1]}"
                if source_number not in location:
                    raise ValueError(f"Topic points to the wrong dialogue section: {citation}")
                phrase = re.findall(r"(?m)^> (.+)$", section)
                speaker = re.search(r"(?m)^- \*\*Speaker\*\* (.+)$", section)[1]
                ref = (work, locator)
                if work == "shri-sai-satcharita":
                    witness = re.search(r"(?m)^- \*\*Witness\*\* \[[^\]]+\]\((https://[^)]+)\)", section)
                    self.entries[ref].append(Verse("\n".join(phrase), witness[1], None, excerpt=True))
                elif len(self.entries[ref]) != 1 or not all(line in self.entries[ref][0].text.splitlines() for line in phrase):
                    raise ValueError(f"Dialogue does not match indexed verse: {citation}")
                self.annotations[ref] = (deity, speaker, [key(term) for term in english])

    def _load_grounded(self, directory):
        self.grounded = json.loads((directory / "grounded.json").read_text(encoding="utf-8"))
        self.translations = {}
        if self.grounded.keys() != PERSONAS.keys():
            raise ValueError("Every published persona must have grounded material.")
        for deity, profile in self.grounded.items():
            for row in profile["verses"]:
                work, locator, end = parse_citation(row["citation"])
                ref = (work, locator)
                if work not in DEITIES[deity][1] or len(self.entries.get(ref, ())) != 1 or end != locator[-1]:
                    raise ValueError(f"Invalid grounded passage: {row['citation']}")
                old = self.annotations.get(ref)
                if ref in self.translations or (old and old[0] != deity):
                    raise ValueError(f"Conflicting grounded passage: {row['citation']}")
                terms = sorted(set((old[2] if old else []) + [key(t) for t in row["topics"]]))
                self.annotations[ref] = (deity, profile["speaker"], terms)
                self.translations[ref] = {
                    "translation": row["translation"],
                    "translation_language": "en",
                    "translation_type": "Devalok working translation",
                    "speech_kind": row.get("speech_kind", "speech"),
                    **({"reflection_hint": row["reflection_hint"]} if row.get("reflection_hint") else {}),
                }
                row["ref"] = ref

    def grounded_catalog(self):
        return {deity: {
            "voice": profile["voice"],
            "verses": [{"passage": self.describe(row["ref"]),
                        "topics": [key(term) for term in row["topics"]]}
                       for row in profile["verses"]],
        } for deity, profile in self.grounded.items()}

    def deity_context(self, deity, question, topic=None, limit=3, archive_query=None, question_en=None, citation=None):
        selected = DEITY_ALIASES.get(title_key(deity))
        if selected not in PERSONAS:
            raise ValueError(f"No published persona for {deity}. Use list_deities.")
        profile = self.grounded_catalog()[selected]
        normalized = key(citation or question)
        locators = set(re.findall(r"(?<![.0-9])[0-9]+(?:[.:][0-9]+){1,2}(?![.0-9])", normalized))
        requested_works = {work for work, aliases in WORKS.items()
                           if any(re.search(r"(?<!\w)" + re.escape(key(alias)) + r"(?!\w)", normalized)
                                  for alias in (work, *aliases))}
        requested_works = {{"ganesha-gita": "ganesha-purana", "markandeya-purana": "devi-mahatmya"}.get(w, w)
                           for w in requested_works}
        try:
            work, locator, end = parse_citation(citation or question)
            if citation and end != locator[-1]:
                raise ValueError("Pass one verified verse locator as citation.")
            requested_works = {work}
            locators = {".".join(map(str, locator))}
        except ValueError:
            if citation:
                raise
        query = key(question_en or question)
        def search_words(text):
            return " " + re.sub(r"[^\w-]+", " ", key(text)) + " "
        primary, hint = search_words(question_en or question), search_words(topic or "")
        matches = []
        for entry in profile["verses"]:
            passage = entry["passage"]
            if locators:
                if passage["locator"] not in {l.replace(":", ".") for l in locators} or (
                        requested_works and passage["work"] not in requested_works):
                    continue
                score = 1
            else:
                score = sum(len(term) * (3 if " " + term + " " in primary else 1 if " " + term + " " in hint else 0)
                            for term in entry["topics"])
            if score:
                matches.append((score, passage))
        matches.sort(key=lambda row: -row[0])
        passages = [passage for _, passage in matches[:limit]]
        scope = DEITIES[selected][1]
        candidates = []
        if locators:
            for work in scope:
                if requested_works and work not in requested_works:
                    continue
                for number in sorted(locators):
                    ref = (work, tuple(map(int, re.split(r"[.:]", number))))
                    if len(self.entries.get(ref, ())) == 1:
                        candidates.append(self.describe(ref))
        elif archive_query or (not passages and any(ord(c) > 127 for c in query)):
            candidates = self.search_passages(archive_query or topic or question, deity=selected, limit=limit)["passages"]
        grounded_refs = {(p["work"], p["locator"]) for p in passages}
        return {"status": "ok" if passages else "no_source",
                "persona": {"id": selected, "name": PERSONAS[selected][0], "voice": profile["voice"]},
                "passages": passages,
                "archive_candidates": [p for p in candidates if (p["work"], p["locator"]) not in grounded_refs][:limit],
                "source_works": list(scope), "guidance": PERSONA_GUIDANCE}

    def list_deities(self):
        return {"deities": [
            {
                "id": deity, "name": name,
                "aliases": DEITIES[deity][0].split("|"),
                "themes": list(themes), "works": list(DEITIES[deity][1]),
            }
            for deity, (name, themes) in PERSONAS.items()
        ], "guidance": PERSONA_GUIDANCE}

    def deity_persona(self, deity):
        selected = DEITY_ALIASES.get(title_key(deity))
        if selected not in PERSONAS:
            raise ValueError(f"No published persona for {deity}. Use list_deities.")
        row = next(d for d in self.list_deities()["deities"] if d["id"] == selected)
        root = self.skills_dir / selected
        return dict(row,
                    skill_markdown=(root / "SKILL.md").read_text(encoding="utf-8"),
                    dialogue_markdown=(root / "references" / "dialogue.md").read_text(encoding="utf-8"),
                    grounded_voice=self.grounded[selected]["voice"],
                    guidance=PERSONA_GUIDANCE)

    def list_texts(self):
        return {"texts": [
            dict(id=work, title=edition["title"], language=edition["language"],
                 coverage=edition["coverage"], available=bool(edition["files"]),
                 license=edition["license"], note=edition.get("blocker"))
            for work, edition in self.editions.items()
        ]}

    def describe(self, ref, script="original"):
        work, locator = ref
        edition = self.editions[work]
        verse, = self.entries[ref]
        annotation = self.annotations.get(ref)
        result = dict(
            work=work, title=edition["title"], locator=".".join(map(str, locator)),
            language=edition["language"], text=verse.text, source_url=verse.url,
            archive_file=verse.archive_file, attribution=edition["credit"],
            license=edition["license"], speaker=annotation[1] if annotation else None,
            excerpt=verse.excerpt,
        )
        result.update(self.translations.get(ref, {}))
        if script == "te" and edition["language"] == "sa" and work != "valmiki-ramayana":
            result["transliteration"] = devanagari_to_telugu(verse.text)
            result["transliteration_script"] = "Telugu"
        return result

    def get_passage(self, citation, context=0, script="original"):
        work, locator, end = parse_citation(citation)
        chapter, first = locator[:-1], locator[-1]
        refs = [(work, (*chapter, n)) for n in range(first, end + 1)]
        missing = [ref[1][-1] for ref in refs if len(self.entries.get(ref, ())) != 1]
        if missing:
            ambiguous = [ref[1][-1] for ref in refs if len(self.entries.get(ref, ())) > 1]
            if ambiguous:
                status = "ambiguous_numbering"
            else:
                status = "archive_pending" if not self.editions[work]["files"] else "not_found"
            return {"status": status, "missing_verses": missing, "passages": []}
        nearby = [(work, (*chapter, n)) for n in range(max(first - context, 1), end + context + 1)]
        passages = [self.describe(ref, script) for ref in nearby if len(self.entries.get(ref, ())) == 1]
        return {"status": "ok", "passages": passages}

    def search_passages(self, query, deity=None, work=None, limit=5):
        query = key(query)
        chosen_work = get_work(work) if work else None
        name = DEITY_ALIASES.get(title_key(deity)) if deity else None
        if deity and name is None:
            raise ValueError(f"Unknown deity: {deity}. Use a Devalok skill name.")
        scope = DEITIES[name][1] if name else self.editions
        matches = {}
        for ref, (_, _, terms) in self.annotations.items():
            if ref[0] not in scope or chosen_work not in (None, ref[0]):
                continue
            weight = sum(len(term) for term in terms if term in query)
            if weight:
                matches[ref] = (weight, "curated_topic")
        for ref, text in self.search_text.items():
            if ref[0] in scope and chosen_work in (None, ref[0]) and query in text:
                matches.setdefault(ref, (1, "original_keyword"))
        ranked = sorted(matches, key=lambda ref: (-matches[ref][0], ref))[:limit]
        return {"status": "ok" if ranked else "not_found", "passages": [
            dict(self.describe(ref), match=matches[ref][1]) for ref in ranked
        ]}
