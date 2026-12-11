"""RSS MCP server."""

import inspect
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ElementTree
from collections import Counter
from pathlib import Path

VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
TYPES = {"string": str, "integer": int}
TOOLS = {}


def tool(description, **arguments):
    """Register a function as a tool; arguments maps names to descriptions."""

    def decorator(func):
        parameters = inspect.signature(func).parameters
        properties = {
            name: {"type": "integer" if param.annotation is int else "string",
                   "description": arguments[name]}
            for name, param in parameters.items()
        }
        required = [name for name, param in parameters.items()
                    if param.default is param.empty]
        TOOLS[func.__name__] = {
            "func": func,
            "info": {
                "name": func.__name__,
                "description": description,
                "inputSchema": {"type": "object", "properties": properties,
                                "required": required},
                "annotations": {"readOnlyHint": True},
            },
        }
        return func

    return decorator


def check_arguments(schema, arguments):
    for name in schema["required"]:
        if name not in arguments:
            raise ValueError(f"Missing argument: {name}")
    for name, value in arguments.items():
        if name not in schema["properties"]:
            raise ValueError(f"Unknown argument: {name}")
        kind = schema["properties"][name]["type"]
        if isinstance(value, bool) or not isinstance(value, TYPES[kind]):
            raise ValueError(f"Argument {name} must be of type {kind}")


def call_tool(params):
    entry = TOOLS[params["name"]]
    arguments = params.get("arguments") or {}
    try:
        check_arguments(entry["info"]["inputSchema"], arguments)
        text, failed = json.dumps(entry["func"](**arguments), indent=2), False
    except Exception as exc:  # a failing tool must not stop the server
        text, failed = f"{type(exc).__name__}: {exc}", True
    return {"content": [{"type": "text", "text": text}], "isError": failed}


def error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id,
            "error": {"code": code, "message": message}}


def handle(message):
    """Return the reply to a message, or None for notifications."""
    if not isinstance(message, dict):
        return error(None, -32600, "Invalid request")
    if "id" not in message:
        return None
    request_id, method = message["id"], message.get("method")
    params = message.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {
            "protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "rss-trends-mcp", "version": "0.1.0"},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [entry["info"] for entry in TOOLS.values()]}
    elif method == "tools/call":
        if params.get("name") not in TOOLS:
            return error(request_id, -32602, f"Unknown tool: {params.get('name')}")
        result = call_tool(params)
    else:
        return error(request_id, -32601, f"Method not found: {method}")
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


MAX_BYTES = 5_000_000
COMMON = set("""about after again also and are been before but can could for from had has
have her his how into its just more most new not now off one our out over says she should
some than that the their them then there they this too under use was were what when where
which who why will with would you your""".split())


def download(source):
    if source.startswith(("http://", "https://")):
        request = urllib.request.Request(source, headers={"User-Agent": "rss-trends-mcp"})
        with urllib.request.urlopen(request, timeout=15) as response:
            data = response.read(MAX_BYTES + 1)
    else:
        with Path(source).expanduser().open("rb") as file:
            data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("The feed is larger than 5 MB")
    if b"<!ENTITY" in data:
        raise ValueError("Feeds that define XML entities are refused")
    return data


def local(element):
    return element.tag.rpartition("}")[2]


def entries(source):
    """Return the items of an RSS or Atom feed."""
    found = []
    for item in ElementTree.fromstring(download(source)).iter():
        if local(item) not in ("item", "entry"):
            continue
        entry = {"title": "", "link": "", "date": ""}
        for child in item:
            name, text = local(child), "".join(child.itertext()).strip()
            if name == "title":
                entry["title"] = text
            elif name == "link" and not entry["link"]:
                entry["link"] = text or child.get("href", "")
            elif name in ("pubDate", "published", "updated", "date") and not entry["date"]:
                entry["date"] = text
        found.append(entry)
    return found


def collect(sources):
    """Read several feeds; a feed that fails does not stop the others."""
    found, errors = [], {}
    for source in filter(None, map(str.strip, sources.split(","))):
        try:
            found += [{**entry, "feed": source} for entry in entries(source)]
        except (OSError, ValueError, ElementTree.ParseError) as exc:
            errors[source] = str(exc)
    return found, errors


@tool("Read the latest items of an RSS or Atom feed.",
      source="Feed URL or file path", limit="Maximum items to return")
def read_feed(source: str, limit: int = 20):
    return entries(source)[:max(1, limit)]


@tool("Find the words that appear in the most headlines across feeds.",
      sources="Feed URLs or file paths, separated by commas",
      limit="Maximum topics to return")
def trending_topics(sources: str, limit: int = 10):
    found, errors = collect(sources)
    counts, examples = Counter(), {}
    for entry in found:
        for word in set(re.findall(r"[^\W\d_]{3,}", entry["title"].lower())) - COMMON:
            counts[word] += 1
            examples.setdefault(word, entry["title"])
    return {"topics": [{"topic": word, "headlines": count, "example": examples[word]}
                       for word, count in counts.most_common(max(1, limit)) if count > 1],
            "errors": errors}


@tool("Find headlines that contain a text, ignoring case.",
      sources="Feed URLs or file paths, separated by commas", text="Text to look for")
def search_feeds(sources: str, text: str):
    found, errors = collect(sources)
    return {"items": [e for e in found if text.lower() in e["title"].lower()],
            "errors": errors}


def serve(stdin, stdout):
    for line in stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            reply = error(None, -32700, "Parse error")
        else:
            reply = handle(message)
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()


def main():
    serve(sys.stdin, sys.stdout)


if __name__ == "__main__":
    main()
