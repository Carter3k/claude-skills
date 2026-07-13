#!/usr/bin/env python3
"""speak_summary.py — Prepare a voicebox.speak-ready payload from arbitrary text.

Stdlib-only. Voicebox's MCP server will happily read back anything it's given,
including secrets pasted into a task summary. This tool sits between "text an
agent wants to say out loud" and the actual `voicebox.speak` tool call: it
strips markdown down to spoken-friendly prose, enforces a length ceiling, and
refuses (nonzero exit, no payload printed) if the text still looks like it
contains a credential after stripping.

This script never calls the MCP server itself — it only prepares and
validates the JSON arguments an agent should then pass to voicebox.speak.

Usage:
    python speak_summary.py --sample
    python speak_summary.py --text "Build finished. 42 tests passed, 0 failed."
    echo "some markdown" | python speak_summary.py --stdin --profile Morgan
    python speak_summary.py --sample --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any

SAMPLE_TEXT = """## Deploy finished

The [staging deploy](https://ci.example.com/run/482) completed.

```
42 tests passed, 0 failed
```

- Build: green
- Latency p99: 210ms
- Next: waiting on review from @alex
"""

VALID_ENGINES = {"qwen", "qwen_custom_voice", "luxtts", "chatterbox", "chatterbox_turbo", "tada", "kokoro"}

# Deliberately conservative: refuse to speak anything that still looks like a
# live credential after markdown stripping. Overheard audio is a real
# exfiltration channel that a text-only redaction linter wouldn't consider.
_SECRET_PATTERNS = [
    re.compile(r"\b[A-Za-z0-9_.-]*(?:secret|token|api[_-]?key|password|passwd)[A-Za-z0-9_.-]*\s*[:=]\s*\S+", re.IGNORECASE),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bBearer\s+[A-Za-z0-9\-._~+/]{20,}\b"),
]


def strip_markdown(text: str) -> str:
    # Fenced code blocks -> a short spoken placeholder (content, not structure, is noise here)
    text = re.sub(r"```.*?```", " [code omitted] ", text, flags=re.DOTALL)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    # Links: keep the anchor text, drop the URL
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # Headings / list markers -> plain sentence breaks
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[-*]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.MULTILINE)
    # Bold/italic markers
    text = re.sub(r"[*_]{1,3}([^*_]+)[*_]{1,3}", r"\1", text)
    # Collapse whitespace
    text = re.sub(r"\n{2,}", ". ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def find_secrets(text: str) -> list[str]:
    hits = []
    for pattern in _SECRET_PATTERNS:
        for m in pattern.finditer(text):
            hits.append(m.group(0)[:60])
    return hits


def build_payload(
    text: str,
    profile: str | None,
    engine: str | None,
    personality: bool,
    language: str | None,
    max_chars: int,
) -> dict[str, Any]:
    spoken = strip_markdown(text)
    secrets = find_secrets(text) + find_secrets(spoken)
    truncated = False
    if len(spoken) > max_chars:
        spoken = spoken[:max_chars].rsplit(" ", 1)[0] + "…"
        truncated = True

    payload: dict[str, Any] = {"text": spoken}
    if profile:
        payload["profile"] = profile
    if engine:
        payload["engine"] = engine
    if personality:
        payload["personality"] = True
    if language:
        payload["language"] = language

    return {
        "payload": payload,
        "tool": "voicebox.speak",
        "original_chars": len(text),
        "spoken_chars": len(spoken),
        "truncated": truncated,
        "secrets_detected": sorted(set(secrets)),
        "verdict": "BLOCKED" if secrets else "READY",
    }


def render_text(r: dict[str, Any]) -> str:
    lines = ["=" * 72, "VOICEBOX SPEAK PAYLOAD BUILDER", "=" * 72, ""]
    if r["verdict"] == "BLOCKED":
        lines.append("BLOCKED — text still looks like it contains a credential after stripping:")
        for s in r["secrets_detected"]:
            lines.append(f"  - {s}")
        lines.append("")
        lines.append("Remove the secret from the source text and re-run. Nothing was emitted.")
        return "\n".join(lines)
    lines.append(f"Original: {r['original_chars']} chars -> Spoken: {r['spoken_chars']} chars"
                 + (" (truncated)" if r["truncated"] else ""))
    lines.append("")
    lines.append("voicebox.speak arguments:")
    lines.append(json.dumps(r["payload"], indent=2))
    lines.append("")
    lines.append(f"Verdict: {r['verdict']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--text", help="Text to prepare for voicebox.speak")
    parser.add_argument("--stdin", action="store_true", help="Read text from stdin")
    parser.add_argument("--sample", action="store_true", help="Use the built-in sample deploy summary")
    parser.add_argument("--profile", help="Voice profile name or ID (omit to use the per-client binding)")
    parser.add_argument("--engine", choices=sorted(VALID_ENGINES), help="TTS engine override")
    parser.add_argument("--personality", action="store_true", help="Route through the profile's personality LLM")
    parser.add_argument("--language", help="Language code, e.g. en")
    parser.add_argument("--max-chars", type=int, default=600, help="Spoken-text length ceiling (default: 600)")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of human-readable output")
    args = parser.parse_args()

    if args.sample:
        text = SAMPLE_TEXT
    elif args.stdin:
        text = sys.stdin.read()
    elif args.text:
        text = args.text
    else:
        parser.print_help()
        return 0

    result = build_payload(text, args.profile, args.engine, args.personality, args.language, args.max_chars)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(render_text(result))
    return 1 if result["verdict"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
