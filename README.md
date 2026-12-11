# rss-trends-mcp: RSS feeds and trending topics for AI assistants

**rss-trends-mcp is an MCP server that lets Claude, Cursor and other AI assistants read RSS and Atom feeds, spot the topics many headlines share, and search the news you follow.**

```bash
pip install git+https://github.com/NHTanvir/rss-trends-mcp
claude mcp add rss-trends -- rss-trends-mcp
```

Then ask: *"What topics are trending in https://hnrss.org/frontpage?"*

No dependencies, no API key, Python 3.10 or later. Works with Claude Code, Claude Desktop, Cursor and any other MCP client that runs stdio servers.

## Tools

| Tool | What it does |
|---|---|
| `read_feed` | Read the latest items of an RSS or Atom feed. |
| `trending_topics` | Find the words that appear in the most headlines across feeds. |
| `search_feeds` | Find headlines that contain a text, ignoring case. |

## Other MCP clients

```json
{ "mcpServers": { "rss-trends": { "command": "rss-trends-mcp" } } }
```

## FAQ

### Does it change anything?

No. It downloads the feeds you name and saves nothing.

### What are its limits?

Trends are counted from words in headlines, and the list of ignored common words is English. Feeds over 5 MB are refused. It requests any URL it is given, so name only feeds you trust.

## Develop

```bash
python -m unittest discover -s tests
```

MIT licensed. Early release (0.1.0): bug reports are welcome.

