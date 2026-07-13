#!/usr/bin/env python3
"""voice_binding_helper.py — Generate a client_id + ready-to-paste MCP config snippet.

Stdlib-only. Voicebox resolves which voice to speak with in this order:
explicit `profile` argument -> per-client binding (looked up by the
X-Voicebox-Client-Id header, configured in Voicebox -> Settings -> MCP) ->
global default voice. This tool slugifies a human-readable client name (e.g.
"Claude Code — billing repo") into a safe header value, validates it, and
emits the matching config snippet for the requested client type.

Usage:
    python voice_binding_helper.py --sample
    python voice_binding_helper.py --from-name "Claude Code" --client-type claude-code
    python voice_binding_helper.py --client-id claude-code --client-type cursor
    python voice_binding_helper.py --sample --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

DEFAULT_URL = "http://127.0.0.1:17493/mcp"
CLIENT_TYPES = ("claude-code", "cursor", "windsurf", "vscode", "stdio")

_UNSAFE_CHARS_RE = re.compile(r"[\r\n\x00]")
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def slugify(name: str) -> str:
    slug = _SLUG_RE.sub("-", name.strip().lower()).strip("-")
    return slug or "client"


def validate_client_id(client_id: str) -> list[str]:
    problems = []
    if not client_id or not client_id.strip():
        problems.append("client_id is empty")
    if _UNSAFE_CHARS_RE.search(client_id):
        problems.append("client_id contains CR/LF/NUL — unsafe as a raw HTTP header value")
    if len(client_id) > 128:
        problems.append(f"client_id is {len(client_id)} chars — keep it short and recognizable in Settings -> MCP")
    return problems


def render_claude_code(client_id: str, url: str) -> str:
    return (
        f'claude mcp add voicebox --transport http --url {url} '
        f'--header "X-Voicebox-Client-Id: {client_id}"'
    )


def render_json_client(client_id: str, url: str) -> dict[str, Any]:
    return {
        "mcpServers": {
            "voicebox": {
                "url": url,
                "headers": {"X-Voicebox-Client-Id": client_id},
            }
        }
    }


def render_stdio(client_id: str) -> dict[str, Any]:
    return {
        "mcpServers": {
            "voicebox": {
                "command": "/Applications/Voicebox.app/Contents/MacOS/voicebox-mcp",
                "env": {"VOICEBOX_CLIENT_ID": client_id},
            }
        }
    }


def build(client_id: str, client_type: str, url: str) -> dict[str, Any]:
    problems = validate_client_id(client_id)
    if client_type == "claude-code":
        snippet: Any = render_claude_code(client_id, url)
        snippet_kind = "shell"
    elif client_type == "stdio":
        snippet = render_stdio(client_id)
        snippet_kind = "json"
    else:
        snippet = render_json_client(client_id, url)
        snippet_kind = "json"

    return {
        "client_id": client_id,
        "client_type": client_type,
        "problems": problems,
        "snippet_kind": snippet_kind,
        "snippet": snippet,
        "verdict": "FAIL" if problems else "READY",
        "next_step": "Voicebox -> Settings -> MCP -> bind this client_id to a voice profile",
    }


def render_text(r: dict[str, Any]) -> str:
    lines = ["=" * 72, "VOICEBOX CLIENT BINDING HELPER", "=" * 72, ""]
    lines.append(f"client_id: {r['client_id']!r}  (type: {r['client_type']})")
    if r["problems"]:
        lines.append("")
        lines.append("Problems:")
        for p in r["problems"]:
            lines.append(f"  - {p}")
    lines.append("")
    lines.append("Config snippet:")
    if r["snippet_kind"] == "shell":
        lines.append(f"  {r['snippet']}")
    else:
        lines.append(json.dumps(r["snippet"], indent=2))
    lines.append("")
    lines.append(f"Verdict: {r['verdict']}")
    lines.append(f"Next step: {r['next_step']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--client-id", help="Explicit client_id to use as the X-Voicebox-Client-Id value")
    parser.add_argument("--from-name", help="Human-readable name to slugify into a client_id")
    parser.add_argument("--client-type", choices=CLIENT_TYPES, default="claude-code", help="Which config format to emit")
    parser.add_argument("--url", default=DEFAULT_URL, help=f"Voicebox MCP endpoint URL (default: {DEFAULT_URL})")
    parser.add_argument("--sample", action="store_true", help="Use a built-in sample (client_id=claude-code)")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of human-readable output")
    args = parser.parse_args()

    if args.sample:
        client_id = "claude-code"
    elif args.client_id:
        client_id = args.client_id
    elif args.from_name:
        client_id = slugify(args.from_name)
    else:
        parser.print_help()
        return 0

    result = build(client_id, args.client_type, args.url)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(render_text(result))
    return 1 if result["verdict"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
