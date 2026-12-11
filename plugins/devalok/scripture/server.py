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
    tool("deity_context", "First choice for a devotional question. Follow the result's guidance for short, in-character prose, not verse-by-verse study notes. Retrieve the selected deity's voice and topical passages with verified speaker, original text, working English translation and citation. Returns archive candidates when a citation or original-language query is supplied. no_source means no curated match, not a refusal: verify archive findings or answer in character as reflection without invented scripture.", {
        "deity": TEXT,
        "question": TEXT,
        "topic": dict(TEXT, description="Optional short English rendering of the user's topic."),
        "archive_query": dict(TEXT, description="Optional original-language token or phrase to search across the full source works. Results are candidates, not verified deity quotations."),
        "limit": {"type":"integer","minimum":1,"maximum":5,"default":3},
    }, ["deity", "question"]),
    tool("list_deities", "List six scripture-inspired Devalok personas and their themes. For a philosophical or devotional question suited to a Hindu scripture perspective, use this to choose a relevant persona, then call deity_context. If the user names a deity, call deity_context directly.", {}, []),
    tool("deity_persona", "Get one published Devalok persona's full skill and dialogue guide by name or ID. Use deity_context first for a grounded response to a question. Do not imply literal divine speech; ground quotations in verified source passages.", {
        "deity": dict(TEXT, description="Deity name or ID, e.g. Krishna, కృష్ణా, Sri Ram, Bajrangbali, or lord-shiva."),
    }, ["deity"]),
    tool("list_texts", "List editions and archive coverage. The Marathi Sai archive has a few cited excerpts while the full work is pending.", {}, []),
    tool("get_passage", "Look up a cited verse or up to 10 verses in one chapter of a pinned edition.", {
        "citation": dict(TEXT, description="Title followed by verse locator, for example భగవద్గీత ౨.౪౭, भगवद्गीता २.४७, or Valmiki Ramayana 6.12.20–21."),
        "context": {"type": "integer", "minimum": 0, "maximum": 3, "default": 0},
        "script": {"type": "string", "enum": ["original", "te"], "default": "original",
                   "description": "Optionally include a Telugu-script rendering for Sanskrit archived in Devanagari."},
    }, ["citation"]),
    tool("search_passages", "Find exact source wording or curated English topics. Translate the intent of a question in any language into a short English topic before calling this tool. For no matches, retry with a shorter English phrase or original wording. A work or deity narrows source scope and does not assert the speaker.", {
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
            "serverInfo": {"name": "devalok-scripture", "version": "0.4.3"},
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
