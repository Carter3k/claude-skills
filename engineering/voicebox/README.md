# voicebox

Local voice-notification integration for [Voicebox](https://github.com/jamiepine/voicebox) — an open-source voice-cloning, text-to-speech, and dictation desktop app with a built-in MCP server. Lets Claude Code (or any MCP-aware client) speak task-completion summaries aloud in a cloned voice, without sending anything to the cloud.

## What this is (and isn't)

This plugin does **not** bundle, fork, or reproduce Voicebox itself — Voicebox is a separate, third-party open-source application you install and run yourself. This plugin adds the pieces a repository of Claude skills can responsibly ship on top of a documented third-party MCP contract:

| Addition | Where | Why |
|---|---|---|
| **Bundled `.mcp.json`** | `.mcp.json` | One-command wiring, matching the `project-management/` Atlassian bundling pattern |
| **3 stdlib Python tools** | `skills/voicebox/scripts/` | Setup/security validator (loopback-only enforcement), safe speak-payload builder (credential refusal), per-client voice-binding config generator |
| **3 in-depth references** (5-6 sources each) | `skills/voicebox/references/` | MCP tool schemas · Security model + client setup · When-to-speak workflow patterns |
| **cs-voicebox-operator persona agent** | `agents/cs-voicebox-operator.md` | Setup-skeptical operator with hard refusals on non-loopback hosts and credential-shaped speak text |
| **`/cs:voicebox` slash command** | `commands/cs-voicebox.md` | `setup` / `speak` / `bind` subcommands |

## Quick start

```bash
# Voicebox itself must already be installed and running: https://voicebox.sh
claude mcp add voicebox --transport http --url http://127.0.0.1:17493/mcp --header "X-Voicebox-Client-Id: claude-code"

# Validate the wiring
python skills/voicebox/scripts/mcp_setup_check.py --sample --live

# Prepare a safe voicebox.speak payload from a task summary
python skills/voicebox/scripts/speak_summary.py --text "Build finished. 42 tests passed."
```

## Hard rules

1. **Loopback only, or add a token.** Voicebox 0.5.x ships with no authentication on its MCP server.
2. **Never speak a credential.** `speak_summary.py` refuses to emit a payload for credential-shaped text.
3. **Voice is a notification channel, not a narration channel.** Speak completions and blockers, not routine steps.

See [`skills/voicebox/SKILL.md`](skills/voicebox/SKILL.md) for the full workflow.

## License

MIT (this plugin). Voicebox itself is a separate project under its own license — see [github.com/jamiepine/voicebox](https://github.com/jamiepine/voicebox).
