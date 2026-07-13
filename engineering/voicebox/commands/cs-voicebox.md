---
name: "cs-voicebox"
description: "/cs:voicebox <setup|speak|bind> [args] — Validate a Voicebox MCP setup, build a safe voicebox.speak payload from text, or generate a per-client voice-binding config snippet. Refuses non-loopback hosts without a token and refuses to speak credential-shaped text."
argument-hint: "setup '<claude mcp add ...>' | speak '<text>' [--profile name] | bind '<client name>' --client-type <type>"
---

# /cs:voicebox — Voicebox MCP Operations

**Command:** `/cs:voicebox <setup|speak|bind> [args]`

Three subcommands, one skill: `engineering/voicebox`.

## `setup` — validate a Voicebox MCP configuration

```bash
python ../skills/voicebox/scripts/mcp_setup_check.py --command "<claude mcp add ...>"
python ../skills/voicebox/scripts/mcp_setup_check.py --config path/to/.mcp.json --live
```

Checks transport, URL host/path, and the `X-Voicebox-Client-Id` header. A non-loopback host is a hard FAIL — Voicebox ships no built-in authentication. `--live` adds a best-effort, short-timeout reachability check; unreachable is expected when the Voicebox desktop app is closed (its backend only listens while the app is open).

## `speak` — build a safe voicebox.speak payload

```bash
python ../skills/voicebox/scripts/speak_summary.py --text "<text>" --profile <name>
```

Strips markdown down to spoken-friendly prose, truncates to a length ceiling (default 600 chars), and **refuses to emit a payload** if the stripped text still matches a credential-shaped pattern (API key, token, password, private key, bearer token). A BLOCKED verdict means fix the source text — never hand-edit around the refusal.

Before calling this, check `../skills/voicebox/references/voice_workflow_patterns.md`: speak for task completion, blockers, and explicit requests; don't speak routine narration, code, or diffs.

## `bind` — generate a per-client voice-binding snippet

```bash
python ../skills/voicebox/scripts/voice_binding_helper.py --from-name "<client name>" --client-type {claude-code,cursor,windsurf,vscode,stdio}
```

Slugifies the name into a header-safe `client_id`, validates it (no CR/LF, reasonable length), and emits the matching config snippet. Bind the resulting `client_id` to a voice profile in Voicebox → Settings → MCP.

## Hard Rules

> Never pass raw text to `voicebox.speak` — always route it through `speak_summary.py` first.
> Never treat a non-loopback Voicebox host as safe — Voicebox 0.5.x has no built-in authentication.

## Workflow

```bash
# 1. First time connecting a client: bind, then validate
python ../skills/voicebox/scripts/voice_binding_helper.py --from-name "Claude Code" --client-type claude-code
python ../skills/voicebox/scripts/mcp_setup_check.py --command "<generated command>" --live

# 2. Every time before speaking: build, then check the verdict
python ../skills/voicebox/scripts/speak_summary.py --text "<summary>"
#   READY   -> pass the printed JSON to voicebox.speak
#   BLOCKED -> remove the secret from the source, re-run
```

## Related

- Agent: [`cs-voicebox-operator`](../agents/cs-voicebox-operator.md)
- Skill: [`voicebox`](../skills/voicebox/SKILL.md)
- Adjacent: `/cs:handoff` (written continuity, not spoken)

---

**Version:** 1.0.0
**Integrates with:** Voicebox (third-party, MIT-licensed, not bundled here)
