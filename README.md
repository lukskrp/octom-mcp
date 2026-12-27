# OCTOM-AI MCP Server & Agent Skill (`octom-mcp`)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![OCTOM-AI](https://img.shields.io/badge/OCTOM--AI-v2.0.0-06B6D4.svg)](https://skarptech.org/download)
[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25688657-1D4E89.svg)](https://doi.org/10.5281/zenodo.25688657)

Official **Model Context Protocol (MCP)** stdio server and **AgentSkills (`SKILL.md`)** companion repository for **[OCTOM-AI v2.0](https://skarptech.org/download)** by **SkarpTech Oy**.

> **Complements your orchestrator — never replaces it.**
> Your LLM agent (Hermes, OpenClaw, Skydive, Grokbot, Muse, Claude Code, Cursor, OpenCode) stays in charge as the brain; OCTOM-AI gives it deterministic, hardware-adaptive hands across **1 to 200+ Windows 11 and Linux workstations** simultaneously with a local-first 4-tier verification cascade and $\mathcal{O}(1)$ self-healing trajectory compilation.

---

## Links & Companion Resources

- **Download OCTOM-AI v2.0 (Free for Personal & Non-Enterprise Use — Windows 11 & Linux `.deb` / `.rpm` / `.tar.gz`)**: https://skarptech.org/download
- **Technical Research Paper (`ST-TR-2026-01`, CC BY 4.0)**:
  - Web Edition & BibTeX: https://skarptech.org/research/octom-ai
  - Direct PDF: https://skarptech.org/research/octom-ai.pdf
  - Zenodo DOI: https://doi.org/10.5281/zenodo.25688657
- **Open-Source Endpoint Client**: https://github.com/lukskrp/OCTOM-Client
- **Enterprise Offline Licensing (RSA-2048, Zero Telemetry)**: https://skarptech.org/octomplans

---

## Quick Start

### 1. Start the Local OCTOM-AI Daemon
Download and install OCTOM-AI v2.0 from [skarptech.org/download](https://skarptech.org/download), then start it (GUI or headless):

```bash
# Windows
OCTOM_AI.exe serve --headless

# Linux
octom-ai serve --headless
```

OCTOM-AI exposes its authenticated local control API on `http://127.0.0.1:9004` and writes a per-user Bearer token automatically (`%APPDATA%\SkarpTech\OCTOM-AI\octom-agent\api_token` on Windows or `~/.local/share/SkarpTech/OCTOM-AI/octom-agent/api_token` on Linux), which `octom-mcp` discovers automatically.

### 2. Install `octom-mcp` (Zero-Clone PyPI / `uvx`)

```bash
# Run directly with uvx (no clone, no manual file paths):
uvx octom-mcp

# Or install globally / into a venv with pip:
pip install octom-mcp

# Optional — install the bundled SKILL.md + references into any agent skills dir:
octom-mcp --install-skill ~/.hermes/skills/octom-ai
```

Or install directly from GitHub:
```bash
pip install git+https://github.com/lukskrp/octom-mcp.git
```

### 3. Connect Your Orchestrator Agent

#### Claude Code / Cursor / Windsurf / Grokbot / Muse (`mcpServers` JSON)
```json
{
  "mcpServers": {
    "octom-ai": {
      "command": "uvx",
      "args": ["octom-mcp", "--api-base", "http://127.0.0.1:9004"]
    }
  }
}
```

#### Hermes Agent
Copy `skills/octom-ai/` into `~/.hermes/skills/octom-ai/` and add to `~/.hermes/config.yaml`:
```yaml
mcp_servers:
  octom-ai:
    command: octom-mcp
    args:
      - --api-base
      - http://127.0.0.1:9004
```

#### OpenClaw
```bash
openclaw mcp add octom-ai --command octom-mcp --arg --api-base --arg http://127.0.0.1:9004
openclaw mcp doctor octom-ai --probe
```

See [skills/octom-ai/references/orchestrator-setup.md](skills/octom-ai/references/orchestrator-setup.md) for full setup guides (including Skydive voice safety practices).

---

## Agent Skill (`SKILL.md`)

This repository follows the [AgentSkills](https://agentskills.io) layout so agents can load both instructions and progressive-disclosure references automatically:

- [`skills/octom-ai/SKILL.md`](skills/octom-ai/SKILL.md) (mirrored at [`SKILL.md`](SKILL.md) for root-level loaders)
- [`skills/octom-ai/references/sequence-schema.md`](skills/octom-ai/references/sequence-schema.md) — Full JSON schema for `mouse_event`, `keyboard_event`, `type_text`, `locate`, `verify`, `anchor`, `wait_settled`, `barrier`, `local_check`, and loops
- [`skills/octom-ai/references/orchestrator-setup.md`](skills/octom-ai/references/orchestrator-setup.md) — MCP/CLI configuration across 7+ orchestrators
- [`skills/octom-ai/references/intervention-playbook.md`](skills/octom-ai/references/intervention-playbook.md) — Tier-3 VLM checkpoint triage and self-healing resolution rules

---

## Exposed MCP Tools (12)

| Tool | Purpose |
| :--- | :--- |
| `octom_list_clients()` | Connected endpoints, capture status, and `client_specs` summaries |
| `octom_get_client_specs(client)` | CPU/RAM/DPI hardware specs & adaptive `timingProfile` multiplier |
| `octom_update_client_specs(...)` | Save/override endpoint hardware profiles and timing multipliers |
| `octom_screenshot(ip)` | Auto-attach headless screen capture and return live JPEG frame |
| `octom_run_sequence(...)` | Validate, adapt timing for endpoint hardware, and dispatch (supports canary waves & circuit breaking) |
| `octom_dry_run_sequence(...)` | Evaluate `locate`, `anchor`, and `verify` gates with zero input injection |
| `octom_adjust_sequence_timing(...)` | Atomically patch event `time`, `settleMs`, or `retryDelayMs` on disk |
| `octom_list_interventions()` | List active checkpoint failures with screenshot path, hardware profile, and Laya-421M triage |
| `octom_resolve_intervention(...)` | Decide `continue` or `abort` and optionally compile self-healing patches to disk |
| `octom_run_status(run_id)` | Query live fleet progress and SQLite checkpoint history |
| `octom_abort(target)` | Immediate kill-switch abort for one client or `"all"` |
| `octom_ask(prompt)` | Natural-language passthrough to the OCTOM-AI prompt interpreter |

---

## Citation

If you use OCTOM-AI or `octom-mcp` in research or engineering reports, please cite:

```bibtex
@techreport{skarp2026octomai,
  author      = {Skarp, Lucas},
  title       = {{OCTOM-AI}: Deterministic Agentic One-to-Many GUI Automation with Hardware-Adaptive Timing, Multi-Tier Verification, and Self-Healing Trajectory Compilation},
  institution = {SkarpTech Oy},
  address     = {Parainen, Finland},
  number      = {ST-TR-2026-01},
  year        = {2026},
  month       = dec,
  doi         = {10.5281/zenodo.25688657},
  url         = {https://skarptech.org/research/octom-ai}
}
```

## License

This MCP bridge and AgentSkills documentation repository is licensed under the **MIT License** (see [LICENSE](LICENSE)). The companion OCTOM-AI server binaries are free for personal and non-enterprise use (with offline RSA-2048 signed Enterprise licenses available at [skarptech.org/octomplans](https://skarptech.org/octomplans)).
