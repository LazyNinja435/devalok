# Devalok Scripture MCP on ChatGPT Sites

The Sites Worker exposes the same read-only `list_texts`, `get_passage`, and
`search_passages` tools as the Python stdio server. The build uses the Python
edition index, curated topics, citations, and tool schemas to generate a
self-contained Worker. The deployed service uses Sites sign-in.

From this directory, run:

```sh
python build.py
node check.mjs
```

To deploy a Site, put its `.openai/hosting.json` in the deployment checkout root
with the assigned `project_id` and `"capabilities": ["mcp"]`. From that root, run
`python plugins/devalok/scripture/site/build.py dist` to generate
`dist/server/index.js`. Publish the resulting Worker using Sites.
