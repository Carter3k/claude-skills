# Voicebox MCP Tool Reference

This reference answers exactly one decision: **what does each Voicebox MCP tool accept and return, and how does it pick a voice?**

Voicebox is a local, open-source voice-cloning and dictation desktop app. Its backend embeds a Model Context Protocol server at `http://127.0.0.1:17493/mcp` so any MCP-aware agent can speak, transcribe, and browse captures without leaving the terminal. The server ships as part of the Voicebox app itself — this skill does not reproduce Voicebox's implementation, it documents the documented contract so an agent can call it correctly.

## The four tools

### `voicebox.speak`

Synthesizes text in a voice profile and returns a generation ID for polling.

| Parameter | Type | Required | Notes |
|---|---|---|---|
| `text` | string | yes | Content to vocalize |
| `profile` | string | no | Voice name or ID, case-insensitive |
| `engine` | enum | no | `qwen`, `qwen_custom_voice`, `luxtts`, `chatterbox`, `chatterbox_turbo`, `tada`, `kokoro` |
| `personality` | boolean | no | Rewrites `text` through the profile's personality LLM before synthesis |
| `language` | string | no | Language code, e.g. `en` |

Response: `{ generation_id, status, profile, source, poll_url }`.

Use `scripts/speak_summary.py` to build this argument set from arbitrary markdown — it strips formatting, enforces a length ceiling, and refuses to emit a payload that still looks like it contains a credential.

### `voicebox.transcribe`

Converts audio to text using Whisper.

| Parameter | Type | Required | Notes |
|---|---|---|---|
| `audio_base64` | string | one-of | Base64-encoded audio |
| `audio_path` | string | one-of | Absolute file path (exactly one of `audio_base64`/`audio_path`) |
| `language` | string | no | Language code |
| `model` | enum | no | `base`, `small`, `medium`, `large`, `turbo` |

Response: `{ text, duration, language, model }`. Ceiling: 200 MB per file. Prefer `audio_base64` over `audio_path` on a shared host — path reads are unrestricted within Voicebox's loopback trust boundary (see `security_and_setup.md`).

### `voicebox.list_captures`

Retrieves recent voice captures with transcripts.

| Parameter | Type | Default |
|---|---|---|
| `limit` | int | 20 (clamped 1–200) |
| `offset` | int | 0 |

Response: `{ captures: [...], total }`.

### `voicebox.list_profiles`

Lists available voice profiles. No parameters.

Response: `{ profiles: [{ id, name, voice_type, language, has_personality }] }`. Call this first when wiring up a new client — it is the cheapest way to confirm the MCP connection works before attempting `speak`.

## Voice resolution order

`voicebox.speak` picks a voice in this precedence, stopping at the first match:

1. **Explicit `profile` argument** — errors if it doesn't match a known profile
2. **Per-client binding** — looked up by the `X-Voicebox-Client-Id` request header against Voicebox → Settings → MCP
3. **Global default** — `capture_settings.default_playback_voice_id`

This is why the client_id header matters even when `profile` is always passed explicitly by convention: omit `profile` on a one-off call and the binding (or the global default) silently takes over. `scripts/voice_binding_helper.py` generates the header value and the matching config snippet per client.

## Per-client binding fields (Voicebox → Settings → MCP)

| Field | Purpose |
|---|---|
| `label` | Display name in the Settings UI, e.g. "Claude Code" |
| `profile_id` | Default voice when `profile` is omitted |
| `default_engine` | TTS engine override for this client |
| `default_personality` | When true, personality mode is on by default |
| `last_seen_at` | Timestamp of the most recent request — the fastest way to confirm a client is actually connected |

## Source authorities

- Voicebox project — `docs.voicebox.sh/overview/mcp-server` (MCP server reference: tool schemas, transport, resolution order)
- Voicebox project — `github.com/jamiepine/voicebox` (README: setup snippets per client, REST API alternative)
- Model Context Protocol specification — `modelcontextprotocol.io` (Streamable HTTP transport, the transport Voicebox's server implements)
- OpenAI Whisper — `github.com/openai/whisper` (the transcription model behind `voicebox.transcribe`'s `model` parameter)
- FastMCP — `github.com/jlowin/fastmcp` (the Python MCP server framework Voicebox's backend is built on)
