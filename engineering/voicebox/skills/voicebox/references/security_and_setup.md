# Voicebox Security Model and Client Setup

This reference answers exactly one decision: **is it safe to wire this MCP server into an agent, and how does each client connect to it?**

## Security model (loopback trust, not zero trust)

Voicebox's own documentation is explicit about the boundary:

- The MCP server binds to `127.0.0.1` — loopback interface only. Nothing outside the host can reach it over the network.
- There is no authentication on the server itself. Any process on the same machine that can open a loopback connection can call every tool, including `speak` and `transcribe`.
- `audio_path` reads in `voicebox.transcribe` are unrestricted within that loopback boundary — any file the Voicebox process can read, an MCP caller can hand it a path to. Prefer `audio_base64` when the host is shared with other users or processes you don't fully trust.
- Voice-cloning consent requirements still apply regardless of the transport — synthesizing someone's voice without consent is a policy and, in many jurisdictions, a legal problem that a loopback-only bind does nothing to solve.

**Hard rule:** if Voicebox is ever pointed at a non-loopback interface — remote mode over a trusted network, a container port-forward, anything reachable from outside the host — put a bearer token or reverse-proxy auth layer in front of it first. There is no built-in authentication to fall back on. `scripts/mcp_setup_check.py` flags a non-loopback host as a hard FAIL for exactly this reason; a WARN would understate the exposure.

## Don't speak secrets aloud

A text-only secrets scanner misses a channel that's specific to voice output: audio can be overheard by anyone in the room, picked up by another device's microphone, or captured by screen/audio recording software that a text-redaction linter never sees. `scripts/speak_summary.py` treats this as its own hard rule — it refuses to emit a `voicebox.speak` payload (nonzero exit, nothing printed) if the stripped text still matches a credential-shaped pattern (API keys, bearer tokens, password/token assignments, private-key blocks). Route the summary through that script before speaking task output, not after.

## Client setup

### Claude Code (HTTP transport)

```bash
claude mcp add voicebox --transport http --url http://127.0.0.1:17493/mcp --header "X-Voicebox-Client-Id: claude-code"
```

### Cursor / Windsurf / VS Code (JSON config)

```json
{
  "mcpServers": {
    "voicebox": {
      "url": "http://127.0.0.1:17493/mcp",
      "headers": { "X-Voicebox-Client-Id": "cursor" }
    }
  }
}
```

### Stdio fallback (clients without HTTP MCP support)

```json
{
  "mcpServers": {
    "voicebox": {
      "command": "/Applications/Voicebox.app/Contents/MacOS/voicebox-mcp",
      "env": { "VOICEBOX_CLIENT_ID": "claude-desktop" }
    }
  }
}
```

The stdio shim waits up to 30 seconds before surfacing a JSON-RPC error, so a slow first response is expected, not a hang.

Generate any of the three snippets (with a validated, header-safe client_id) via `scripts/voice_binding_helper.py --client-type {claude-code,cursor,windsurf,vscode,stdio}`.

## Troubleshooting

**First check, always:** confirm the Voicebox desktop app is running. The backend only listens while the app is open — a closed app looks identical to a misconfigured client from the caller's side (connection refused).

**Validate wiring independently of any agent:**

```bash
npx @modelcontextprotocol/inspector http://127.0.0.1:17493/mcp
```

Start with `voicebox.list_profiles` — it takes no arguments and needs no voice cloned yet, so it's the cheapest signal that the connection itself works before debugging `speak`.

**Run the setup checker before wiring a new client:**

```bash
python scripts/mcp_setup_check.py --command "claude mcp add voicebox ..." 
python scripts/mcp_setup_check.py --config path/to/.mcp.json --live
```

`--live` performs a best-effort, short-timeout GET against the configured URL. An unreachable result is expected when the desktop app is closed — treat it as a WARN to investigate, not a script failure.

## Source authorities

- Voicebox project — `docs.voicebox.sh/overview/mcp-server` (security model: loopback bind, no built-in auth, roadmap note on bearer tokens)
- Voicebox project — `github.com/jamiepine/voicebox` (per-client setup snippets, stdio shim behavior)
- OWASP — Server-Side Request Forgery and Trust Boundary guidance (loopback-bound services are a trust boundary, not a security boundary, once anything else on the host is untrusted)
- Model Context Protocol specification — `modelcontextprotocol.io` (transport security expectations for local MCP servers)
- Anthropic — MCP Inspector documentation (`github.com/modelcontextprotocol/inspector`) (independent tool-call verification before trusting an agent integration)
