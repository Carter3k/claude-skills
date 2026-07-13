---
name: voicebox
description: Validate and safely speak agent output through a local Voicebox MCP server (open-source voice cloning, text-to-speech, and dictation). Builds voicebox.speak-ready payloads with markdown stripped and credential-shaped content refused, checks a claude mcp add command or .mcp.json entry against Voicebox's loopback-only security model, and generates per-client voice-binding config snippets. Use when connecting Claude Code or another MCP client to a local Voicebox instance, when an agent needs to speak a task-completion summary aloud, or when the user asks to set up voice notifications, dictation, or a cloned voice for coding sessions.
license: MIT
metadata:
  integrates_with: "Voicebox (github.com/jamiepine/voicebox, voicebox.sh) — third-party open-source app, not bundled or forked here"
  version: 1.0.0
---

# Voicebox

Voicebox ships a built-in MCP server (`http://127.0.0.1:17493/mcp`, Streamable HTTP) that lets any MCP-aware client speak in a cloned voice, transcribe audio, and browse captures and profiles. This skill does not implement Voicebox — it wraps the documented MCP contract with deterministic setup validation, a safe text-to-speech payload builder, and per-client config generation. See [references/mcp_tool_reference.md](references/mcp_tool_reference.md) for the full parameter schemas.

## Hard rules

1. **Loopback only, or add a token.** Voicebox 0.5.x ships with no authentication on its MCP server. A non-loopback host accepts unauthenticated requests from anyone who can reach it — `scripts/mcp_setup_check.py` FAILs this, it does not just warn.
2. **Never speak a credential.** `scripts/speak_summary.py` refuses to emit a payload for text that still looks like an API key, token, password, or private key after markdown stripping. Overheard audio is an exfiltration channel a text-only linter would miss.
3. **Voice is a notification, not a narration channel.** Speak task completion, blockers, and explicit requests. Don't speak routine step-by-step progress, code, diffs, or anything the user is already reading on screen. See [references/voice_workflow_patterns.md](references/voice_workflow_patterns.md).
4. **`personality: true` is opt-in.** Default to the literal text; only rephrase through a personality voice when the user has set one up and asked for it.

## Setup

```bash
claude mcp add voicebox --transport http --url http://127.0.0.1:17493/mcp --header "X-Voicebox-Client-Id: claude-code"
```

Validate any setup command or `.mcp.json` entry before relying on it:

```bash
python scripts/mcp_setup_check.py --command "claude mcp add voicebox ..."
python scripts/mcp_setup_check.py --sample --live   # best-effort reachability check
```

Generate a header-safe client_id and the matching snippet for another client:

```bash
python scripts/voice_binding_helper.py --from-name "Claude Code" --client-type cursor
```

Full setup + troubleshooting: [references/security_and_setup.md](references/security_and_setup.md).

## Speaking safely

Never pass raw markdown or an unreviewed string straight to `voicebox.speak`. Build the payload first:

```bash
python scripts/speak_summary.py --text "## Build finished\n42 tests passed." --profile Morgan
```

This strips code fences, links, and heading markers down to spoken-friendly prose, truncates to a length ceiling, and blocks (nonzero exit, no output) if the stripped text still contains a credential pattern. Pass the resulting JSON as the arguments to `voicebox.speak`. `voicebox.list_profiles` takes no arguments and is the cheapest way to confirm the connection works before calling `speak`.

## Workflow

1. Confirm the Voicebox desktop app is running — its MCP backend only listens while the app is open.
2. Run `mcp_setup_check.py` against the configured client before trusting it.
3. Call `voicebox.list_profiles` to confirm wiring and see available voices.
4. Build every spoken payload through `speak_summary.py`; never hand-write the `text` argument for anything longer than a short literal string.
5. Call `voicebox.speak` with the generated payload.

## References

- [mcp_tool_reference.md](references/mcp_tool_reference.md) — full schemas for `speak`, `transcribe`, `list_captures`, `list_profiles`, and voice-resolution order
- [security_and_setup.md](references/security_and_setup.md) — loopback trust model, per-client setup snippets, troubleshooting
- [voice_workflow_patterns.md](references/voice_workflow_patterns.md) — when to speak versus print, and how to shape text for listening

## Tooling

- `scripts/mcp_setup_check.py` — validates transport/URL/header against Voicebox's documented contract
- `scripts/speak_summary.py` — markdown-to-spoken-text payload builder with credential refusal
- `scripts/voice_binding_helper.py` — client_id slugifier + per-client config snippet generator

Agent: `cs-voicebox-operator`. Command: `/cs:voicebox`.

---

**Version:** 1.0.0
**Integrates with:** Voicebox (third-party, MIT-licensed, not bundled here)
