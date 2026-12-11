// The build prepends the corpus data and tool schemas from the Python server.
const SITE_VERSION = "2026-07-28";
const HTTP_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26"];
const serverInfo = { name: "devalok-scripture", version: "0.4.4" };
const capabilities = { tools: {} };
const combining = new Set(data.combining);
const editions = new Map(data.texts.texts.map(edition => [edition.id, edition]));

function key(text) {
  let normalized = "";
  let latin = false;
  const folded = Array.from(text, char => data.folds[char] ?? char.toLowerCase()).join("");
  for (const char of folded.normalize("NFD")) {
    if (!combining.has(char)) {
      latin = /\p{Script=Latin}/u.test(char);
    } else if (latin) {
      continue;
    }
    normalized += data.digits[char] ?? char;
  }
  return normalized.normalize("NFC").replace(/[\s\u001c-\u001f\u0085]+/gu, " ").trim();
}

function aliasKey(text) {
  return key(text).replaceAll("-", " ");
}

class InputError extends Error {}

function resolveWork(title) {
  const alias = Object.hasOwn(data.aliases, aliasKey(title)) ? data.aliases[aliasKey(title)] : null;
  if (!alias) throw new InputError("Unknown text: " + title + ". Use list_texts for edition identifiers.");
  const work = { "ganesha-gita": "ganesha-purana", "markandeya-purana": "devi-mahatmya" }[alias] ?? alias;
  return { work, alias };
}

async function readWork(work) {
  const bytes = Uint8Array.from(atob(data.chunks[work]), char => char.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(stream).json();
}

function describe(work, locator, row, script = "original") {
  const edition = editions.get(work);
  const [text, sourceId, , speaker = null] = row;
  const [sourceUrl, archiveFile] = data.sources[sourceId];
  const passage = {
    work, title: edition.title, locator, language: edition.language, text,
    source_url: sourceUrl, archive_file: archiveFile, attribution: data.credits[work],
    license: edition.license, speaker, excerpt: archiveFile === null,
    ...data.translationsByWork[work]?.[locator],
  };
  if (script === "te" && edition.language === "sa" && work !== "valmiki-ramayana") {
    passage.transliteration = Array.from(text, char => data.translations[char] ?? char).join("");
    passage.transliteration_script = "Telugu";
  }
  return passage;
}

async function getPassage({ citation, context = 0, script = "original" }) {
  const match = /^(.+?) (\d+(?: *[.:] *\d+){1,2})(?: *[-–] *(\d+))?$/.exec(key(citation));
  if (!match) {
    throw new InputError("Give a title and a numbered citation, such as భగవద్గీత ౨.౪౭ or Ganesha Gita 1.16.");
  }
  const [, title, numbers, last] = match;
  const { work, alias } = resolveWork(title);
  const location = numbers.match(/\d+/g).map(value => BigInt(value));
  if (alias === "ganesha-gita" && location.length === 2 && location[0] >= 1n && location[0] <= 11n) {
    location.splice(0, 1, 2n, 137n + location[0]);
  }
  if (work === "devi-mahatmya" && alias !== "markandeya-purana" && location.length === 2
      && location[0] >= 1n && location[0] <= 13n) {
    location[0] += 80n;
  }
  const size = ["bhagavata-purana-book-10", "valmiki-ramayana", "ganesha-purana"].includes(work) ? 3 : 2;
  if (location.length !== size || location.some(number => number < 1n)) {
    throw new InputError("Use " + size + " positive citation numbers for " + work + ".");
  }
  const first = location.pop();
  const end = last ? BigInt(last) : first;
  if (end < first || end - first > 9n) {
    throw new InputError("Request up to 10 consecutive verses in one chapter.");
  }

  const rows = await readWork(work);
  const locator = number => [...location, number].join(".");
  const missing = [];
  let ambiguous = false;
  for (let number = first; number <= end; number++) {
    const row = rows[locator(number)];
    if (!row) missing.push(Number(number));
    if (row === null) ambiguous = true;
  }
  if (missing.length) {
    const status = ambiguous ? "ambiguous_numbering" : editions.get(work).available ? "not_found" : "archive_pending";
    return { status, missing_verses: missing, passages: [] };
  }
  const passages = [];
  const start = first - BigInt(context);
  for (let number = start < 1n ? 1n : start; number <= end + BigInt(context); number++) {
    const ref = locator(number);
    if (rows[ref]) passages.push(describe(work, ref, rows[ref], script));
  }
  return { status: "ok", passages };
}

function rank(left, right) {
  if (left.weight !== right.weight) return right.weight - left.weight;
  if (left.work !== right.work) return left.work < right.work ? -1 : 1;
  const a = left.locator.split(".").map(Number);
  const b = right.locator.split(".").map(Number);
  for (let index = 0; index < a.length; index++) {
    if (a[index] !== b[index]) return a[index] - b[index];
  }
  return 0;
}

async function searchPassages({ query, deity, work, limit = 5 }) {
  const normalized = key(query);
  const chosenWork = work ? resolveWork(work).work : null;
  const deityKey = deity && aliasKey(deity);
  const name = deityKey && Object.hasOwn(data.deityAliases, deityKey) ? data.deityAliases[deityKey] : null;
  if (deity && !name) throw new InputError("Unknown deity: " + deity + ". Use a Devalok skill name.");
  const scope = name ? data.scopes[name] : editions.keys();
  const matches = [];
  for (const id of scope) {
    if (chosenWork && id !== chosenWork) continue;
    const rows = await readWork(id);
    for (const locator in rows) {
      const row = rows[locator];
      if (!row) continue;
      const [, , searchable, , terms = []] = row;
      let weight = 0;
      for (const term of terms) {
        if (normalized.includes(term)) weight += Array.from(term).length;
      }
      if (!weight && !searchable.includes(normalized)) continue;
      const candidate = {
        work: id, locator, row, weight: weight || 1, match: weight ? "curated_topic" : "original_keyword",
      };
      if (matches.length === limit && rank(candidate, matches.at(-1)) >= 0) continue;
      matches.push(candidate);
      matches.sort(rank);
      if (matches.length > limit) matches.pop();
    }
  }
  return {
    status: matches.length ? "ok" : "not_found",
    passages: matches.map(({ work, locator, row, match }) => ({ ...describe(work, locator, row), match })),
  };
}

function validate(args, schema) {
  if (!args || typeof args !== "object" || Array.isArray(args)) {
    throw new InputError("Tool arguments must be an object.");
  }
  if (Object.keys(args).some(name => !Object.hasOwn(schema.properties, name))
      || schema.required.some(name => !Object.hasOwn(args, name))) {
    throw new InputError("Required or recognized tool fields are missing or incorrect.");
  }
  for (const [name, value] of Object.entries(args)) {
    const field = schema.properties[name];
    if (field.type === "integer") {
      if (!Number.isInteger(value) || value < field.minimum || value > field.maximum) {
        throw new InputError(name + " must be an integer within the documented range.");
      }
    } else if (typeof value !== "string" || !value.trim() || Array.from(value).length > field.maxLength) {
      throw new InputError(name + " must be nonempty text within the documented length.");
    }
    if (field.enum && !field.enum.includes(value)) {
      throw new InputError(name + " must be one of " + field.enum.join(", ") + ".");
    }
  }
}

async function groundedContext({ deity, question, topic, limit = 3, archive_query, question_en, citation }) {
  const alias = aliasKey(deity);
  const id = Object.hasOwn(data.deityAliases, alias) ? data.deityAliases[alias] : null;
  if (!id || !Object.hasOwn(data.grounded, id)) throw new InputError("No published persona for " + deity + ". Use list_deities.");
  const profile = data.grounded[id];
  const normalized = key(citation || question);
  let locators = [...normalized.matchAll(/(?<![.0-9])[0-9]+(?:[.:][0-9]+){1,2}(?![.0-9])/g)]
    .map(([number]) => number.replaceAll(":", "."));
  const escaped = term => Array.from(term, c => /[\p{L}\p{N}\p{M} -]/u.test(c) ? c : "\\" + c).join("");
  let requestedWorks = Object.entries(data.workAliases)
    .filter(([work, aliases]) => [work, ...aliases].some(name => new RegExp("(?<![\\p{L}\\p{N}_])" + escaped(key(name)) + "(?![\\p{L}\\p{N}_])", "u").test(normalized)))
    .map(([work]) => ({ "ganesha-gita": "ganesha-purana", "markandeya-purana": "devi-mahatmya" })[work] ?? work);
  const exact = /^(.+?) (\d+(?: *[.:] *\d+){1,2})(?: *[-–] *(\d+))?$/.exec(normalized);
  if (citation && (!exact || !Object.hasOwn(data.aliases, aliasKey(exact[1])) || (exact[3] && Number(exact[3]) !== Number(exact[2].match(/\d+/g).at(-1))))) {
    throw new InputError("Pass one verified verse locator as citation.");
  }
  if (exact) {
    const name = aliasKey(exact[1]);
    if (Object.hasOwn(data.aliases, name)) {
      const { work, alias: editionAlias } = resolveWork(exact[1]);
      const location = exact[2].match(/\d+/g).map(Number);
      if (editionAlias === "ganesha-gita" && location.length === 2 && location[0] >= 1 && location[0] <= 11) {
        location.splice(0, 1, 2, 137 + location[0]);
      }
      if (work === "devi-mahatmya" && editionAlias !== "markandeya-purana" && location.length === 2
          && location[0] >= 1 && location[0] <= 13) location[0] += 80;
      requestedWorks = [work];
      locators = [location.join(".")];
    }
  }
  const words = value => " " + key(value).replace(/[^\p{L}\p{N}\p{M}_-]+/gu, " ") + " ";
  const primary = words(question_en || question), hint = words(topic || "");
  const passages = profile.verses.map(({topics, passage}) => {
    const score = locators.length
      ? Number(locators.includes(passage.locator) && (!requestedWorks.length || requestedWorks.includes(passage.work)))
      : topics.reduce((total, term) => total + (Array.from(term).length * (primary.includes(" " + term + " ") ? 3 : hint.includes(" " + term + " ") ? 1 : 0)), 0);
    return { score, passage };
  }).filter(({score}) => score > 0).sort((a,b) => b.score - a.score).slice(0,limit).map(({passage}) => passage);
  const scope = data.scopes[id];
  let candidates = [];
  if (locators.length) {
    for (const work of scope) {
      if (requestedWorks.length && !requestedWorks.includes(work)) continue;
      const rows = await readWork(work);
      for (const locator of [...new Set(locators)].sort()) {
        const row = rows[locator];
        if (row) candidates.push(describe(work, locator, row));
      }
    }
  } else if (archive_query || (!passages.length && /[^\x00-\x7f]/u.test(key(topic || question)))) {
    candidates = (await searchPassages({ query: archive_query || topic || question, deity: id, limit })).passages;
  }
  return { status: passages.length ? "ok" : "no_source",
    persona: { id, name: data.personas[id].name, voice: profile.voice },
    passages, archive_candidates: candidates.filter(p => !passages.some(g => p.work === g.work && p.locator === g.locator)).slice(0, limit),
    source_works: scope, guidance: data.deityCatalog.guidance };
}

const handlers = new Map([
  ["deity_context", groundedContext],
  ["list_deities", () => data.deityCatalog],
  ["deity_persona", ({ deity }) => {
    const alias = aliasKey(deity);
    const id = Object.hasOwn(data.deityAliases, alias) ? data.deityAliases[alias] : null;
    if (!id || !Object.hasOwn(data.personas, id)) throw new InputError("No published persona for " + deity + ". Use list_deities.");
    return data.personas[id];
  }],
  ["list_texts", () => data.texts],
  ["get_passage", getPassage],
  ["search_passages", searchPassages],
]);
const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
});

async function mcp(request, publicRequest) {
  let rpc;
  const respond = (field, value, status) => json({ jsonrpc: "2.0", id: rpc?.id ?? null, [field]: value }, status);
  const error = (code, message, status) => respond("error", { code, message }, status);
  const reply = value => respond("result", value);
  try {
    rpc = await request.json();
  } catch {
    return error(-32700, "Invalid JSON.", 400);
  }
  if (!rpc || rpc.jsonrpc !== "2.0" || typeof rpc.method !== "string") {
    return error(-32600, "Invalid JSON-RPC request.", 400);
  }
  if (rpc.method.startsWith("notifications/")) return new Response(null, { status: 202 });
  const params = rpc.params === undefined ? {} : rpc.params;
  if (!params || typeof params !== "object" || Array.isArray(params)) {
    return error(-32602, "Expected named parameters.");
  }
  switch (rpc.method) {
    case "server/discover":
      return reply({ supportedVersions: [SITE_VERSION], capabilities, serverInfo });
    case "initialize":
      return reply({
        protocolVersion: HTTP_VERSIONS.includes(params.protocolVersion) ? params.protocolVersion : HTTP_VERSIONS[0],
        capabilities, serverInfo, instructions: data.deityCatalog.guidance,
      });
    case "ping":
      return reply({});
    case "tools/list":
      return reply({ tools: data.tools });
    case "tools/call":
      break;
    default:
      return error(-32601, "Method not found.");
  }

  if (!publicRequest && !request.headers.get("oai-authenticated-user-id")) {
    return reply({ isError: true, content: [{ type: "text", text: "Connect through the private Devalok Site plugin." }] });
  }
  const tool = data.tools.find(({ name }) => name === params.name);
  if (!tool) return error(-32602, "Unknown tool.");
  const args = params.arguments === undefined ? {} : params.arguments;
  try {
    validate(args, tool.inputSchema);
    const result = await handlers.get(tool.name)(args);
    return reply({ content: [{ type: "text", text: JSON.stringify(result) }], structuredContent: result });
  } catch (cause) {
    if (cause instanceof InputError) return reply({ isError: true, content: [{ type: "text", text: cause.message }] });
    console.error(cause);
    return error(-32603, "The scripture archive could not be read.");
  }
}

const page = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Devalok Scripture MCP</title><style>body{font:1.125rem/1.6 Georgia,serif;background:#faf6ed;color:#282419;margin:0}main{max-width:39rem;margin:12vh auto;padding:0 1.5rem}h1{line-height:1.15;font-size:clamp(2rem,7vw,3.6rem);color:#5a261a}code{font-size:.9em}a{color:#732d1c}</style><main><h1>Devalok Scripture MCP</h1><p>Look up verses, search the archive, and use six scripture-inspired deity personas in your MCP client.</p><p>Connect your MCP client to <code>/scripture-mcp</code> (no sign-in required). <a href="https://github.com/LazyNinja435/devalok/blob/main/sources/README.md">Source editions and licenses</a>.</p><p>Try asking for Bhagavad Gita 2.47 with a Telugu transliteration.</p></main></html>';

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const publicRequest = url.pathname === "/scripture-mcp";
    if (url.pathname === "/mcp" || publicRequest) {
      if (request.method !== "POST") {
        return new Response(null, { status: 405, headers: { allow: "POST" } });
      }
      const origin = request.headers.get("origin");
      if (origin && origin !== url.origin) return json({ error: "Origin is not allowed." }, 403);
      return mcp(request, publicRequest);
    }
    if (url.pathname === "/" && request.method === "GET") {
      return new Response(page, {
        headers: {
          "content-type": "text/html; charset=utf-8",
          "content-security-policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'",
          "x-content-type-options": "nosniff",
        },
      });
    }
    return new Response(null, { status: 404 });
  },
};
