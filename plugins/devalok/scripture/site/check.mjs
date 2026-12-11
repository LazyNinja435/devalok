import assert from "node:assert/strict";
import { resolve } from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";

const workerPath = process.argv[2]
  ? pathToFileURL(resolve(process.argv[2]))
  : new URL("./dist/server/index.js", import.meta.url);
const { default: worker } = await import(workerPath.href);
const url = "https://devalok.test/mcp";
const request = (body, headers = {}) => worker.fetch(new Request(url, {
  method: "POST",
  headers,
  body: JSON.stringify(body),
}));

const calls = [
  ["list_texts", {}],
  ...[
    ["Mahadev", "How do I learn to be more patient?"],
    ["Shiva", "What is anger?"],
    ["Shiva", "how do I configure a printer?"],
    ["Shiva", "Shiva Gita 13.23"],
    ["Shiva", "Shiva Gita 13.2"],
    ["Shiva", "What does Bhagavad Gita 2.47 say?"],
    ["Krishna", "How can I stop worrying about results?"],
    ["Rama", "How do I keep a promise?"],
    ["Hanuman", "How can I reassure someone?"],
    ["Ganapati", "How do I begin learning?"],
    ["Durga", "How can I find courage?"],
    ["Durga", "How do I learn to love someone unconditionally like you love us?"],
  ].map(([deity, question]) => ["deity_context", { deity, question }]),
  ["deity_context", { deity: "Krishna", question: "Why do some people suffer more than others?" }],
  ["deity_context", { deity: "Krishna", question: "Bhagavad Gita 2.1" }],
  ["deity_context", { deity: "Krishna", question: "A thought on the nature of sorrow", archive_query: "दुःख" }],
  ["list_deities", {}],
  ["deity_context", { deity: "Shiva", question: "జీవితం యొక్క ఉద్దేశం ఏమిటి?", question_en: "What is the purpose of life if we are going to die?", citation: "Shiva Gita 14.7" }],
  ["deity_context", { deity: "Shiva", question: "jeevitham yokka uddesam emiti?", question_en: "What is the purpose of life if we are going to die?" }],
  ["deity_context", { deity: "Shiva", question: "On life", citation: "Bhagavad Gita 2.47" }],
  ["deity_context", { deity: "Durga", question: "how to learn to love someone unconditionally like you love us?", topic: "unconditional love and devotion" }],
  ["deity_persona", { deity: "Krishna" }],
  ["deity_persona", { deity: "Bajrangbali" }],
  ["deity_persona", { deity: "Shirdi Sai Baba" }],
  ["deity_persona", { deity: "../lord-shiva" }],
  ["search_passages", { query: "rama", deity: "lord-hanuman" }],
  ["get_passage", { citation: "భగవద్గీత ౨.౪౭", context: 1, script: "te" }],
  ["get_passage", { citation: "Valmiki Ramayana 6.12.20–21" }],
  ["get_passage", { citation: "Ganesha Gita 1.16" }],
  ["get_passage", { citation: "Devi Mahatmya 10.3" }],
  ["get_passage", { citation: "Shri Sai Satcharita 2.68" }],
  ["get_passage", { citation: "Shri Sai Satcharita 40.1" }],
  ["search_passages", { query: "work without attachment to results", deity: "కృష్ణుడు" }],
  ["search_passages", { query: "कर्मण्येवाधिकारस्ते", work: "भगवद्गीता" }],
  ["search_passages", { query: "dharma", limit: 10 }],
  ["search_passages", { query: "rama", limit: 10 }],
  ["get_passage", { citation: "Gita 2.47", context: 4 }],
];
const rpc = (method, params, id = 1) => ({ jsonrpc: "2.0", id, method, params });
const messages = [rpc("tools/list", {}, 0), ...calls.map(([name, args], index) =>
  rpc("tools/call", { name, arguments: args }, index + 1))];

const reference = spawnSync(process.env.DEVALOK_PYTHON || "python", [
  fileURLToPath(new URL("../server.py", import.meta.url)),
], { input: messages.map(message => JSON.stringify(message)).join("\n") + "\n", encoding: "utf8" });
assert.equal(reference.status, 0, reference.error?.message || reference.stderr);
const expected = reference.stdout.trim().split("\n").map(line => JSON.parse(line));
for (const [index, message] of messages.entries()) {
  const response = await request(message, { "oai-authenticated-user-id": "test-user" });
  assert.equal(response.status, 200);
  const actual = await response.json();
  assert.equal(actual.id, expected[index].id);
  assert.equal(actual.result.isError, expected[index].result.isError);
  assert.deepEqual(actual.result.structuredContent, expected[index].result.structuredContent);
  if (!actual.result.structuredContent) assert.deepEqual(actual.result, expected[index].result);
}

assert.deepEqual((await (await request(rpc("server/discover"))).json()).result.supportedVersions, ["2026-07-28"]);
assert.equal((await (await request(rpc("initialize", { protocolVersion: "2025-03-26" }))).json()).result.protocolVersion, "2025-03-26");
assert.equal((await request({ jsonrpc: "2.0", method: "notifications/initialized" })).status, 202);
assert.equal((await worker.fetch(new Request(url))).status, 405);
assert.equal((await request(messages[1], { origin: "https://other.test" })).status, 403);
assert.equal((await (await request(messages[1])).json()).result.isError, true);
assert.equal((await worker.fetch(new Request("https://devalok.test/"))).status, 200);
const publicUrl = "https://devalok.test/scripture-mcp";
for (const [index, message] of messages.entries()) {
  const result = await worker.fetch(new Request(publicUrl, {
    method: "POST", headers: { "content-type": "application/json" },
    body: JSON.stringify(message),
  }));
  assert.equal(result.status, 200);
  const actual = await result.json();
  assert.equal(actual.id, expected[index].id);
  assert.equal(actual.result.isError, expected[index].result.isError);
  assert.deepEqual(actual.result.structuredContent, expected[index].result.structuredContent);
  if (!actual.result.structuredContent) assert.deepEqual(actual.result, expected[index].result);
}
assert.equal((await worker.fetch(new Request(publicUrl))).status, 405);
assert.equal((await worker.fetch(new Request(publicUrl, {
  method: "POST", headers: { origin: "https://other.test" },
  body: JSON.stringify(messages[1]),
}))).status, 403);
console.log("Worker matches the Python MCP for all parity cases. Discovery and access checks passed.");
