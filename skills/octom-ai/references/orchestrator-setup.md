# Orchestrator Setup Guide (Hermes, OpenClaw, Skydive, Grokbot, Muse, Claude Code, Cursor)

OCTOM-AI exposes a single **MCP stdio server** (`octom-mcp` / `server.py`) that talks to the local OCTOM-AI daemon (`http://127.0.0.1:9004`) authenticated with the per-user Bearer token.

## Prerequisites
```bash
# Install the MCP bridge (Python 3.11+):
pip install git+https://github.com/lukskrp/octom-mcp.git
# (Or from a local clone: pip install -r requirements.txt)

# Download & start the OCTOM-AI v2.0 daemon (https://skarptech.org/download):
# Windows: OCTOM_AI.exe serve --headless
# Linux:   octom-ai serve --headless
```

## 1. Hermes Agent
Copy `skills/octom-ai/` into your Hermes skills directory (`~/.hermes/skills/octom-ai/`) and register the MCP server in `~/.hermes/config.yaml`:
```yaml
mcp_servers:
  octom-ai:
    command: octom-mcp
    args:
      - --api-base
      - http://127.0.0.1:9004
```

## 2. OpenClaw
```bash
openclaw mcp add octom-ai \
  --command octom-mcp \
  --arg --api-base --arg http://127.0.0.1:9004

openclaw mcp doctor octom-ai --probe
```

## 3. Claude Code / Cursor / Windsurf / Grokbot / Muse (Standard `mcpServers` JSON)
Add to `.mcp.json` / `mcp_config.json`:
```json
{
  "mcpServers": {
    "octom-ai": {
      "command": "octom-mcp",
      "args": [
        "--api-base",
        "http://127.0.0.1:9004"
      ]
    }
  }
}
```
Point your agent's skill loader at `skills/octom-ai/SKILL.md` (or repo-root `SKILL.md`).

## 4. Skydive (Voice & Vision Computer-Use Orchestrator)
- Register the MCP server via the same stdio config above (or allow terminal CLI calls to `OCTOM_AI.exe` / `octom-ai`).
- **Voice safety practice:** Instruct Skydive to call `octom_list_clients()` first, confirm target count verbally with the user when targeting >1 PC, and bind "stop / abort" voice commands to `octom_abort(target="all")`.

## Environment Variables
| Variable | Purpose |
|---|---|
| `OCTOM_API_BASE` | Override API base URL (default `http://127.0.0.1:9004`) |
| `OCTOM_API_TOKEN` | Explicit Bearer token (auto-discovered from AppData / `~/.local/share` if unset) |
