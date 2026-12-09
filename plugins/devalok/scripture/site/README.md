# Devalok Scripture MCP on ChatGPT Sites

The Sites Worker exposes the same six read-only tools (including grounded deity context, persona discovery and source lookup) as the Python stdio server. The build uses the Python
edition index, curated topics, citations, and tool schemas to generate a
self-contained Worker. Sites keeps its native `/mcp` connection behind sign-in. The public streaming HTTP endpoint is `/scripture-mcp`; it shares the same read-only tools and requires no sign-in.

From this directory, run:

```sh
python build.py
node check.mjs
```

To deploy a Site, put its `.openai/hosting.json` in the deployment checkout root
with the assigned `project_id` and `"capabilities": ["mcp"]`. From that root, run
`python plugins/devalok/scripture/site/build.py dist` to generate
`dist/server/index.js`. Publish the resulting Worker using Sites.
