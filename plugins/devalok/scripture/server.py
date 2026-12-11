"""Read-only MCP over UTF-8 stdio. Stdout is reserved for JSON-RPC."""

import json
import sys
from pathlib import Path

from corpus import Corpus, PERSONA_GUIDANCE

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
ANNOTATIONS = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
TEXT = {"type": "string", "minLength": 1, "maxLength": 512}


def tool(name, description, properties, required):
    return dict(name=name, description=description, annotations=ANNOTATIONS, inputSchema={
        "type": "object", "properties": properties, "required": required, "additionalProperties": False,
    })


TOOLS = [
    tool("deity_context", "Final step for a devotional answer after list_deities → list_texts → search_passages → get_passage. Pass the user's exact question and, when not in English (including Romanized Telugu), a faithful English translation of the entire question in question_en. Pass the verified verse locator as citation if one matches. Then use the result's guidance to respond in the original language, in character. no_source means reflect without inventing scripture.", {
        "deity": TEXT,
        "question": dict(TEXT, description="Exact original question in the user's language."),
        "question_en": dict(TEXT, description="For non-English or romanized non-English input, translate the whole question faithfully into English before searching. Pass that same full translation here, not a topic tag."),
        "citation": dict(TEXT, description="One exact work and verse locator verified via get_passage; do not supply a guessed or wrong-speaker citation."),
        "topic": dict(TEXT, description="Optional topic hint. Does not replace the full question or its English translation."),
        "archive_query": dict(TEXT, description="Optional original-language token or phrase to search across the full source works. Results are candidates, not verified deity quotations."),
        "limit": {"type":"integer","minimum":1,"maximum":5,"default":3},
    }, ["deity", "question"]),
    tool("list_deities", "Start here for named or unnamed devotional questions. Then list_texts, select the published deity and work, search_passages, verify with get_passage, then deity_context. Say when substituting an unavailable deity. Translate the full question before search if needed; reply in the original language.", {}, []),
    tool("deity_persona", "Get one published Devalok persona's full skill and dialogue guide by name or ID. For a new devotional question, start with list_deities and follow its lookup workflow. Do not imply literal divine speech; ground quotations in verified source passages.", {
        "deity": dict(TEXT, description="Deity name or ID, e.g. Krishna, కృష్ణా, Sri Ram, Bajrangbali, or lord-shiva."),
    }, ["deity"]),
    tool("list_texts", "List available editions and archive coverage. In devotional lookup, call immediately after list_deities, choose a work linked to a published deity, then call search_passages in that work.", {}, []),
    tool("get_passage", "Look up a cited verse or up to 10 verses in one chapter of a pinned edition. For devotional questions, verify the best search candidate here before passing its citation to deity_context.", {
        "citation": dict(TEXT, description="Title followed by verse locator, for example భగవద్గీత ౨.౪౭, भगवद्गीता २.४७, or Valmiki Ramayana 6.12.20–21."),
        "context": {"type": "integer", "minimum": 0, "maximum": 3, "default": 0},
        "script": {"type": "string", "enum": ["original", "te"], "default": "original",
                   "description": "Optionally include a Telugu-script rendering for Sanskrit archived in Devanagari."},
    }, ["citation"]),
    tool("search_passages", "Find exact source wording or curated English topics. For non-English, translate the full question first. In devotional lookup, scope this search to the work chosen from list_texts and the selected deity, then verify with get_passage. For no matches, retry a specific English phrase or original wording. Scope alone does not verify the speaker.", {
        "query": TEXT, "deity": TEXT, "work": TEXT,
        "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5},
    }, ["query"]),
]
BY_NAME = {definition["name"]: definition for definition in TOOLS}


def validate(arguments, schema):
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be an object.")
    properties = schema["properties"]
    if arguments.keys() - properties.keys() or set(schema["required"]) - arguments.keys():
        raise ValueError("Required or recognized tool fields are missing or incorrect.")
    for name, value in arguments.items():
        field = properties[name]
        if field["type"] == "integer":
            if type(value) is not int or not field["minimum"] <= value <= field["maximum"]:
                raise ValueError(f"{name} must be an integer within the documented range.")
        elif not isinstance(value, str) or not value.strip() or len(value) > field.get("maxLength", 512):
            raise ValueError(f"{name} must be nonempty text within the documented length.")
        if "enum" in field and value not in field["enum"]:
            raise ValueError(f"{name} must be one of {', '.join(field['enum'])}.")


def handle(request, corpus):
    method = request.get("method")
    params = request.get("params", {})
    if not isinstance(params, dict):
        return {"error": {"code": -32602, "message": "Expected named parameters."}}
    if method == "initialize":
        version = params.get("protocolVersion")
        return {"result": {
            "protocolVersion": version if version in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "devalok-scripture", "version": "0.4.4"},
            "instructions": PERSONA_GUIDANCE,
        }}
    if method == "ping":
        return {"result": {}}
    if method == "tools/list":
        return {"result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name not in BY_NAME:
            return {"error": {"code": -32602, "message": "Unknown tool."}}
        arguments = params.get("arguments", {})
        try:
            validate(arguments, BY_NAME[name]["inputSchema"])
            data = getattr(corpus, name)(**arguments)
        except ValueError as error:
            return {"result": {"isError": True, "content": [{"type": "text", "text": str(error)}]}}
        return {"result": {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                           "structuredContent": data}}
    return {"error": {"code": -32601, "message": "Method not found."}}


def serve():
    corpus = Corpus(Path(__file__).resolve().parent)
    for line in sys.stdin.buffer:
        response_id = None
        try:
            request = json.loads(line)
        except ValueError:
            response = {"error": {"code": -32700, "message": "Invalid JSON."}}
        else:
            if not isinstance(request, dict) or request.get("jsonrpc") != "2.0" or "method" not in request:
                response = {"error": {"code": -32600, "message": "Invalid JSON-RPC request."}}
            elif "id" not in request:
                continue
            else:
                response_id = request["id"]
                response = handle(request, corpus)
        payload = json.dumps(dict(jsonrpc="2.0", id=response_id, **response), ensure_ascii=False)
        sys.stdout.buffer.write((payload + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    serve()
