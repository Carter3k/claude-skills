#!/usr/bin/env python3
"""mcp_setup_check.py — Validate a Voicebox MCP server configuration.

Stdlib-only. Parses either a `claude mcp add voicebox ...` command line or a
`.mcp.json` snippet and checks it against Voicebox's documented contract:

  - transport is "http" and the URL path ends in /mcp
  - host is loopback (127.0.0.1 / localhost) — Voicebox ships with no
    authentication, so a non-loopback host is a real exposure, not a style nit
  - the X-Voicebox-Client-Id header is present, non-empty, and safe to send
    as a raw HTTP header value (no CR/LF — header injection guard)

No live network calls are made unless --live is passed explicitly; even then
the request is best-effort with a short timeout (Voicebox's backend only
listens while the desktop app is open, so unreachable is an expected state,
not a script bug).

Usage:
    python mcp_setup_check.py --sample
    python mcp_setup_check.py --command 'claude mcp add voicebox --transport http --url http://127.0.0.1:17493/mcp --header "X-Voicebox-Client-Id: claude-code"'
    python mcp_setup_check.py --config path/to/.mcp.json
    python mcp_setup_check.py --sample --live
    python mcp_setup_check.py --sample --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from typing import Any, Optional

SAMPLE_COMMAND = (
    'claude mcp add voicebox --transport http '
    '--url http://127.0.0.1:17493/mcp '
    '--header "X-Voicebox-Client-Id: claude-code"'
)

HEADER_NAME = "x-voicebox-client-id"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
_CONTROL_CHAR_RE = re.compile(r"[\r\n\x00]")


def parse_command(command: str) -> dict[str, Any]:
    """Extract transport/url/headers from a `claude mcp add` invocation."""
    url_match = re.search(r"--url\s+(\S+)", command)
    transport_match = re.search(r"--transport\s+(\S+)", command)
    header_matches = re.findall(r'--header\s+"([^"]+)"|--header\s+(\S+)', command)
    headers: dict[str, str] = {}
    for quoted, bare in header_matches:
        raw = quoted or bare
        if ":" in raw:
            key, _, val = raw.partition(":")
            headers[key.strip()] = val.strip()
    return {
        "transport": transport_match.group(1) if transport_match else None,
        "url": url_match.group(1) if url_match else None,
        "headers": headers,
    }


def parse_config(config: dict[str, Any]) -> dict[str, Any]:
    """Extract transport/url/headers from a `.mcp.json` server entry."""
    server = config
    if "mcpServers" in config:
        servers = config["mcpServers"]
        server = servers.get("voicebox") or next(iter(servers.values()), {})
    return {
        "transport": server.get("type") or server.get("transport"),
        "url": server.get("url"),
        "headers": server.get("headers", {}),
    }


def _finding(level: str, rule: str, detail: str) -> dict[str, str]:
    return {"level": level, "rule": rule, "detail": detail}


def check_transport(parsed: dict[str, Any]) -> dict[str, str]:
    transport = (parsed.get("transport") or "").lower()
    if transport in ("http", "sse"):
        return _finding("PASS", "transport", f"transport={transport!r} (streamable HTTP-family)")
    return _finding("FAIL", "transport", f"transport={transport!r} — expected 'http' for Voicebox's MCP server")


def check_url(parsed: dict[str, Any]) -> list[dict[str, str]]:
    findings = []
    url = parsed.get("url") or ""
    m = re.match(r"^https?://([^:/]+)(?::(\d+))?(/.*)?$", url)
    if not m:
        findings.append(_finding("FAIL", "url_shape", f"could not parse a host from url={url!r}"))
        return findings
    host, port, path = m.group(1), m.group(2), m.group(3) or ""
    if not path.rstrip("/").endswith("/mcp"):
        findings.append(_finding("WARN", "url_path", f"path={path!r} does not end in /mcp"))
    else:
        findings.append(_finding("PASS", "url_path", f"path={path!r} targets the MCP endpoint"))
    if host in LOOPBACK_HOSTS:
        findings.append(_finding("PASS", "url_host", f"host={host!r} is loopback-only"))
    else:
        findings.append(_finding(
            "FAIL", "url_host",
            f"host={host!r} is NOT loopback. Voicebox 0.5.x ships no authentication — "
            "a non-loopback host accepts unauthenticated requests from anyone who can "
            "reach it. Add a bearer token in front of it (reverse proxy) before doing this.",
        ))
    if port and port != "17493":
        findings.append(_finding("WARN", "url_port", f"port={port!r} differs from Voicebox's documented default 17493"))
    return findings


def check_header(parsed: dict[str, Any]) -> list[dict[str, str]]:
    findings = []
    headers = {k.lower(): v for k, v in (parsed.get("headers") or {}).items()}
    value = headers.get(HEADER_NAME)
    if value is None:
        findings.append(_finding(
            "FAIL", "client_id_header",
            "X-Voicebox-Client-Id header is missing — speak calls will fall back to the "
            "global default voice instead of this client's bound voice.",
        ))
        return findings
    if not value.strip():
        findings.append(_finding("FAIL", "client_id_header", "X-Voicebox-Client-Id is present but empty"))
    elif _CONTROL_CHAR_RE.search(value):
        findings.append(_finding("FAIL", "client_id_header", "X-Voicebox-Client-Id contains CR/LF — header injection risk, reject it"))
    else:
        findings.append(_finding("PASS", "client_id_header", f"X-Voicebox-Client-Id={value!r}"))
    return findings


def live_reachability(url: str, timeout: float = 2.0) -> dict[str, str]:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout):
            pass
        return _finding("PASS", "live_reachability", f"{url} responded")
    except urllib.error.HTTPError as e:
        # Any HTTP response (even 4xx/5xx) proves something is listening.
        return _finding("PASS", "live_reachability", f"{url} responded with HTTP {e.code}")
    except (urllib.error.URLError, OSError, ValueError) as e:
        return _finding(
            "WARN", "live_reachability",
            f"{url} unreachable ({e}). Confirm the Voicebox desktop app is running — "
            "its MCP backend only listens while the app is open.",
        )


def analyze(parsed: dict[str, Any], live: bool) -> dict[str, Any]:
    findings = [check_transport(parsed)] + check_url(parsed) + check_header(parsed)
    if live and parsed.get("url"):
        findings.append(live_reachability(parsed["url"]))
    fails = [f for f in findings if f["level"] == "FAIL"]
    warns = [f for f in findings if f["level"] == "WARN"]
    verdict = "FAIL" if fails else ("WARN" if warns else "PASS")
    return {"parsed": parsed, "findings": findings, "verdict": verdict}


def render_text(result: dict[str, Any]) -> str:
    lines = ["=" * 72, "VOICEBOX MCP SETUP CHECK", "=" * 72, ""]
    lines.append(f"Parsed config: {json.dumps(result['parsed'])}")
    lines.append("")
    for f in result["findings"]:
        lines.append(f"  [{f['level']:4s}] {f['rule']:20s} {f['detail']}")
    lines.append("")
    lines.append("-" * 72)
    lines.append(f"Verdict: {result['verdict']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--command", help="A `claude mcp add ...` command string to validate")
    parser.add_argument("--config", help="Path to a .mcp.json file to validate")
    parser.add_argument("--sample", action="store_true", help="Validate Voicebox's own documented sample command")
    parser.add_argument("--live", action="store_true", help="Best-effort live reachability check (network, short timeout)")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of human-readable output")
    args = parser.parse_args()

    if args.config:
        try:
            with open(args.config, "r", encoding="utf-8") as f:
                config = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"error: could not read/parse {args.config}: {e}", file=sys.stderr)
            return 2
        parsed = parse_config(config)
    elif args.command:
        parsed = parse_command(args.command)
    else:
        parsed = parse_command(SAMPLE_COMMAND)

    result = analyze(parsed, live=args.live)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(render_text(result))
    return 0 if result["verdict"] != "FAIL" else 1


if __name__ == "__main__":
    sys.exit(main())
