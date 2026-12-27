---
name: octom-ai
description: >-
  Orchestrate deterministic mouse/keyboard automation, live screen capture,
  hardware-aware timing adaptation, and 3-tier OCR/Laya/VLM self-healing across
  one or many Windows or Linux endpoints via OCTOM-AI (MCP or CLI). Use when
  automating GUI workflows, driving multi-PC fleets, diagnosing or resolving
  visual checkpoint interventions, or authoring executable OCTOM sequence JSONs.
version: "2.0.0"
license: Proprietary-Free-Personal-Enterprise-Paid
compatibility: >-
  Requires OCTOM-AI v2.0+ daemon listening on localhost:9004 (Windows OCTOM_AI.exe
  or Linux octom-ai). MCP mode requires Python 3.11+ with mcp and pillow.
platforms:
  - windows
  - linux
metadata:
  hermes:
    category: gui-automation
    tags:
      - gui-automation
      - rpa
      - fleet-orchestration
      - vision-verification
      - mcp
      - windows
      - linux
    requires_toolsets:
      - terminal
      - mcp
  openclaw:
    requires:
      bins:
        - python3
    optional_env:
      - OCTOM_API_TOKEN
      - OCTOM_API_BASE
---

# OCTOM-AI Agent Skill â€” Hybrid Deterministic + Vision Fleet Automation

You control **OCTOM-AI** (via **MCP tools** or **CLI**: `OCTOM_AI.exe` on Windows, `octom-ai` on Linux) to execute deterministic serialized GUI input sequences across one or many networked endpoints while using OCR/Vision checkpoints (`verify` / `locate`) and per-client hardware context (`client_specs/`) to self-heal timing drift and UI anomalies.

> **Why Hybrid?** Standard clicks and keystrokes replay natively at 0 vision tokens. Vision/OCR gates fire *only* at state-dependent steps, and Tier-2 (Laya Neural Router) + Tier-3 (your external VLM) intervene only when a checkpoint fails.

## When to Use & Orchestrator Safety Guardrails

- **Voice & Consumer Agents (Skydive, Muse):** Before dispatching a sequence that modifies files, clicks destructive buttons, or targets **more than 1 machine**, summarize the target count, actions, and visual gates and ask the human for confirmation. Always keep `octom_abort` ready as an instant kill-switch.
- **Autonomous & Technical Agents (Hermes, Grokbot, OpenClaw, Claude Code, Cursor):** Prefer MCP tools when connected; fall back to synchronous CLI commands (`run --wait`, `intervene --wait`) in shell-only sandboxes. Never guess coordinates blindlyâ€”capture a fresh `octom_screenshot(ip)` or use `locate` / `anchor` nodes.

## Canonical 6-Step Workflow

1. **Discover Clients & Hardware Profiles**
   - MCP: `octom_list_clients()`, `octom_get_client_specs(client="")`
   - CLI: `OCTOM_AI.exe clients` / `octom-ai specs list`
2. **Inspect Live Screen (Authoring or Diagnosing)**
   - MCP: `octom_screenshot(ip)` (auto-attaches headless capture)
   - CLI: `OCTOM_AI.exe capture <clientIpOrName>`
3. **Author or Adapt Sequence JSON**
   - Attach `verify` / `locate` gates to state-dependent steps. Prefer `ocrText` or anchor-relative offsets over raw fixed pixels.
   - Adapt timing for slower hardware: `octom_adjust_sequence_timing(...)` or `octom-ai seq adjust-timing <seq.json> --client <client>`.
   - Full node schema & examples: see `references/sequence-schema.md`.
4. **Execute Sequence**
   - MCP: `octom_run_sequence(sequence_json_or_path, targets="all", auto_adjust_timing=True)`
   - CLI: `OCTOM_AI.exe run <seq.json> --targets <ip1,ip2|all> --wait`
   - **CLI Exit Codes:** `0` = completed, `1` = error, `2` = wait timeout, **`3` = `INTERVENTION_REQUIRED`** (external agent VLM needed).
5. **Monitor & Resolve Checkpoints (Tier-3 VLM Loop)**
   - MCP: `octom_list_interventions()` â†’ inspect screenshot + `clientSpec` + `layaRecommendation` â†’ `octom_resolve_intervention(intervention_id, decision="continue"|"abort", adjust_event_time_ms=..., adjust_verify_settle_ms=...)`.
   - CLI: `OCTOM_AI.exe interventions` / `OCTOM_AI.exe intervene <id> --decision continue --settle-ms 2000 --wait`
   - Detailed decision rules: see `references/intervention-playbook.md`.
6. **Verify Completion or Emergency Stop**
   - MCP: `octom_run_status(run_id)` | Emergency stop: `octom_abort(target="all")`
   - CLI: `OCTOM_AI.exe status` | `OCTOM_AI.exe abort --target all`

## MCP Tool Quick Reference

| Tool | Purpose |
|---|---|
| `octom_list_clients()` | Connected endpoints, attach status, and `client_specs` summaries |
| `octom_get_client_specs(client)` | CPU/RAM/screen/DPI & `timingProfile` multiplier |
| `octom_update_client_specs(...)` | Update hardware specs or timing overrides in `client_specs/` |
| `octom_screenshot(ip)` | Auto-attach headless capture and return live JPEG frame |
| `octom_run_sequence(...)` | Validate, hardware-adapt timing, and dispatch sequence (supports canary waves) |
| `octom_dry_run_sequence(...)` | Preview `locate`/`anchor`/`verify` gates with zero input injection |
| `octom_adjust_sequence_timing(...)` | Patch `time`, `settleMs`, or `retryDelayMs` in a JSON file |
| `octom_list_interventions()` | Active verification failures with screenshot path + Laya triage |
| `octom_resolve_intervention(...)` | Decide `continue` or `abort` and optionally patch sequence timing |
| `octom_run_status(run_id)` | Query live run progress and SQLite checkpoint history |
| `octom_abort(target)` | Immediate kill-switch abort for one client or `"all"` |
| `octom_ask(prompt)` | Natural-language passthrough to the OCTOM-AI prompt engine |

## Hard Rules (Violations Reject or Cause Stuck Inputs)

1. **Ascending `order` integers:** Every node MUST have an integer `order` in ascending sequence starting from `1`. Anchor nodes (`verify`, `locate`, `type_text`, `section`, `loop_end`, `local_check`) bind to the preceding event's order.
2. **Pair every press with release:** Every `keyboard_event` with `kstate: "keydown"` MUST have a matching `kstate: "keyup"` for the same `keyCode`. Every `mouse_event` with `mstate: "down"` MUST have a matching `mstate: "up"` for the same button (513/514 LMB, 516/517 RMB, 519/520 MMB). Otherwise the remote OS keeps keys/buttons stuck!
3. **NEVER put `{` or `}` in `label`, `prompt`, or `ocrCondition`:** The server's placeholder expansion pass corrupts raw braces. Use `$(secret:Name)`, `$(clientIp)`, or `$(machineName)` inside `type_text.value` only.
4. **ASCII-only in `type_text`:** Non-ASCII characters are skipped at dispatch. Use `keyboard_event` or clipboard shortcuts for localized Unicode text.
5. **One `verify` per `order`:** Multiple `verify` nodes on the same `order` overwrite each other (`locate` supports multiples).
6. **Respect settle times & safety gates:** Keep `time >= 150` ms around UI-transitioning clicks. Safety gates default to `onFail: "pause"`; never use `skip` on a gate whose failure cascades into destructive clicks, and never use `abort` on cosmetic checks.
7. **Authentication:** Local control API (`http://127.0.0.1:9004`) requires the per-user Bearer token (`OCTOM_API_TOKEN` or auto-discovered from `%APPDATA%/SkarpTech/OCTOM-AI/octom-agent/api_token` on Windows / `~/.local/share/SkarpTech/OCTOM-AI/octom-agent/api_token` on Linux).

## References (Load Only When Needed)

- `references/sequence-schema.md` â€” Complete JSON schema for all node types, mouse/VK codes, and examples.
- `references/orchestrator-setup.md` â€” MCP/CLI configuration snippets for Hermes, OpenClaw, Skydive, Grokbot, Muse, Claude Code, and Cursor.
- `references/intervention-playbook.md` â€” How to evaluate Tier-3 VLM interventions and tune `settleMs`/`time` without guesswork.
