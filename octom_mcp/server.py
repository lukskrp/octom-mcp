#!/usr/bin/env python3
"""OCTOM-AI Agentic MCP Bridge.

Exposes OCTOM-AI directly to AI agents (Hermes, OpenClaw, Skydive, Grokbot,
Muse, Claude Code, Cursor, OpenCode) over MCP stdio, talking to the live
OCTOM-AI server API (http://127.0.0.1:9004) and the client_specs/ directory.

Tools:
  octom_list_clients()            connected clients + attach state + hardware specs
  octom_get_client_specs(client)  read client CPU/RAM/timing profile from client_specs/
  octom_update_client_specs(...)  update client hardware profile & timing multiplier
  octom_screenshot(ip)            auto-attach headless capture & return live JPEG frame
  octom_run_sequence(...)         validate, adapt timing for client hardware & dispatch directly
  octom_dry_run_sequence(...)     preview locate/anchor/verify targets without injecting input
  octom_adjust_sequence_timing()  adjust event delay (time) or verify settleMs in sequence file
  octom_list_interventions()      list verification checkpoint failures & hardware context
  octom_resolve_intervention(...) intervene on a checkpoint failure & optionally compile recovery
  octom_run_status(run_id)        query recent run sessions and checkpoint history
  octom_abort(target)             emergency kill-switch abort for one client or all
  octom_ask(prompt)               natural-language passthrough to OCTOM-AI prompt engine
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ImageContent, TextContent

STATE = Path("./agent_state")
SPECS_DIR = Path("./client_specs")
API_BASE = os.environ.get("OCTOM_API_BASE", "http://127.0.0.1:9004").rstrip("/")

MSTATE = {"move", "down", "up", "scroll_up", "scroll_down"}
KSTATE = {"keydown", "keyup"}
VERIFY_BACKENDS = {"ocr", "vlm", "ocr_then_vlm"}
MATCH_MODES = {"contains", "exact", "regex"}
ON_FAIL = {"pause", "abort", "skip", "goto"}
LOCATE_BACKENDS = {
    "template", "ocr", "template_then_ocr",
    "uia", "atspi", "uia_then_ocr", "uia_then_template_then_ocr",
}
LOCATE_FAIL = {"fallback", "pause", "abort", "skip", "goto"}
ANCHOR_ORIGINS = {"top_left", "center", "bottom_right"}


def safe_name(ip: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", ip)


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _load_api_token() -> str:
    env_tok = os.environ.get("OCTOM_API_TOKEN", "").strip()
    if env_tok:
        return env_tok
    candidates = [STATE / "api_token"]
    appdata = os.environ.get("APPDATA", "")
    localappdata = os.environ.get("LOCALAPPDATA", "")
    for root in (appdata, localappdata):
        if root:
            candidates.append(Path(root) / "SkarpTech" / "OCTOM-AI" / "octom-agent" / "api_token")
            candidates.append(Path(root) / "OCTOM-AI" / "octom-agent" / "api_token")
    home = Path.home()
    candidates.extend([
        home / "AppData" / "Roaming" / "SkarpTech" / "OCTOM-AI" / "octom-agent" / "api_token",
        home / "AppData" / "Roaming" / "OCTOM-AI" / "octom-agent" / "api_token",
        home / ".local" / "share" / "SkarpTech" / "OCTOM-AI" / "octom-agent" / "api_token",
        home / ".local" / "share" / "OCTOM-AI" / "octom-agent" / "api_token",
        home / ".config" / "SkarpTech" / "OCTOM-AI" / "octom-agent" / "api_token",
    ])
    for cand in candidates:
        try:
            if cand.is_file():
                tok = cand.read_text(encoding="utf-8").strip()
                if tok:
                    return tok
        except Exception:
            continue
    return ""


def _atomic_write_text(path: Path, text: str) -> None:
    path = path.resolve()
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def api_call(method: str, path: str, payload: dict | None = None) -> dict:
    url = f"{API_BASE}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"}
    token = _load_api_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8", errors="replace")
            parsed = json.loads(err_body)
            if isinstance(parsed, dict):
                parsed.setdefault("ok", False)
                return parsed
        except Exception:
            pass
        return {"ok": False, "error": f"HTTP {e.code}: {e.reason}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def validate_sequence(seq) -> tuple:
    """Strict structural validation. Returns (nodes, summary, warnings, errors)."""
    warnings, errors = [], []
    if not isinstance(seq, list):
        return [], {}, [], ["sequence must be a JSON array of nodes"]

    counts: dict = {}
    last_order: int | None = None
    open_keys: dict[int, int] = {}
    open_mouse_buttons: dict[int, int] = {}
    btn_down_to_up = {513: 514, 516: 517, 519: 520}
    btn_up_to_down = {514: 513, 517: 516, 520: 519}

    for i, node in enumerate(seq):
        tag = "node[%d]" % i
        if not isinstance(node, dict):
            errors.append("%s: not an object" % tag)
            continue
        t = node.get("type")
        counts[t] = counts.get(t, 0) + 1
        order = node.get("order")
        if not isinstance(order, int):
            errors.append("%s: 'order' int is required" % tag)
        else:
            if last_order is not None and order < last_order:
                warnings.append("%s: order %d decreases after %d (must be ascending)" % (tag, order, last_order))
            last_order = order

        if t == "mouse_event":
            for f in ("x", "y", "mouseButton", "scrollDelta", "time"):
                if not isinstance(node.get(f), int):
                    errors.append("%s: mouse_event.%s must be int" % (tag, f))
            ms = node.get("mstate")
            if ms not in MSTATE:
                errors.append("%s: mstate must be one of %s" % (tag, sorted(MSTATE)))
            else:
                mb = node.get("mouseButton")
                if ms == "down" and mb in btn_down_to_up:
                    open_mouse_buttons[mb] = open_mouse_buttons.get(mb, 0) + 1
                elif ms == "up" and mb in btn_up_to_down:
                    down_code = btn_up_to_down[mb]
                    if open_mouse_buttons.get(down_code, 0) > 0:
                        open_mouse_buttons[down_code] -= 1
                    else:
                        warnings.append("%s: mouse up (%d) without preceding down" % (tag, mb))
            anchor = node.get("anchor")
            if anchor is not None:
                if not isinstance(anchor, dict) or not anchor.get("ref"):
                    errors.append("%s: mouse_event.anchor must be an object with 'ref'" % tag)
                elif anchor.get("origin", "center") not in ANCHOR_ORIGINS:
                    warnings.append("%s: unknown anchor.origin %r" % (tag, anchor.get("origin")))
        elif t == "keyboard_event":
            kc = node.get("keyCode")
            if not isinstance(kc, int):
                errors.append("%s: keyCode must be int" % tag)
            ks = node.get("kstate")
            if ks not in KSTATE:
                errors.append("%s: kstate must be one of %s" % (tag, sorted(KSTATE)))
            elif isinstance(kc, int):
                if ks == "keydown":
                    open_keys[kc] = open_keys.get(kc, 0) + 1
                elif ks == "keyup":
                    if open_keys.get(kc, 0) > 0:
                        open_keys[kc] -= 1
                    else:
                        warnings.append("%s: keyup for keyCode %d without preceding keydown" % (tag, kc))
        elif t == "verify":
            if node.get("backend", "ocr_then_vlm") not in VERIFY_BACKENDS:
                warnings.append("%s: unknown backend, loader falls back to ocr_then_vlm" % tag)
            if node.get("matchMode", "contains") not in MATCH_MODES:
                warnings.append("%s: unknown matchMode, loader falls back to contains" % tag)
            if node.get("onFail", "pause") not in ON_FAIL:
                warnings.append("%s: unknown onFail, loader falls back to pause" % tag)
            for f in ("label", "prompt", "ocrCondition"):
                if any(c in str(node.get(f, "")) for c in "{}"):
                    warnings.append("%s: %s contains braces (corrupted by placeholder pass)" % (tag, f))
        elif t == "locate":
            if node.get("backend", "template_then_ocr") not in LOCATE_BACKENDS:
                warnings.append("%s: unknown backend, loader falls back to template_then_ocr" % tag)
            if node.get("onFail", "fallback") not in LOCATE_FAIL:
                warnings.append("%s: unknown onFail, loader falls back to fallback" % tag)
            if (
                not node.get("template")
                and not node.get("ocrText")
                and not node.get("controlName")
                and not node.get("automationId")
            ):
                warnings.append("%s: no template, ocrText, controlName, or automationId -- node is inert" % tag)
        elif t == "type_text":
            v = str(node.get("value", ""))
            if any(ord(c) > 127 for c in v):
                warnings.append("%s: non-ASCII chars cannot be typed (skipped at dispatch)" % tag)
        elif t in ("section", "loop_end", "local_check", "wait_settled", "barrier"):
            pass
        else:
            errors.append("%s: unknown node type %r" % (tag, t))

    for kc, count in sorted(open_keys.items()):
        if count > 0:
            warnings.append("unpaired keydown for keyCode %d (%d missing keyup)" % (kc, count))
    for mb, count in sorted(open_mouse_buttons.items()):
        if count > 0:
            warnings.append("unpaired mouse down %d (%d missing up)" % (mb, count))

    summary = {"nodes": len(seq), "by_type": counts}
    return seq, summary, warnings, errors


mcp = FastMCP("octom-ai")


@mcp.tool()
def octom_list_clients() -> str:
    """List connected clients, headless screen capture state, and hardware specs from client_specs/."""
    live = api_call("GET", "/api/clients")
    if live.get("ok"):
        return json.dumps(live, indent=2)
    data = read_json(STATE / "clients.json", {"clients": []})
    return json.dumps(data, indent=2)


@mcp.tool()
def octom_get_client_specs(client: str = "") -> str:
    """Get hardware specifications and timing profile for a connected client (or all clients if empty)."""
    q = f"?client={urllib.parse.quote(client)}" if client else ""
    live = api_call("GET", f"/api/specs{q}")
    if live.get("ok"):
        return json.dumps(live, indent=2)
    if SPECS_DIR.exists():
        if client:
            candidate = SPECS_DIR / f"{safe_name(client)}.json"
            if candidate.exists():
                return candidate.read_text(encoding="utf-8")
        idx = SPECS_DIR / "index.json"
        if idx.exists():
            return idx.read_text(encoding="utf-8")
    return json.dumps({"ok": False, "error": "No hardware specs found"})


@mcp.tool()
def octom_update_client_specs(
    computer_name: str,
    ip_address: str,
    cpu_model: str = "Unknown CPU",
    cpu_cores: int = 4,
    cpu_clock_mhz: int = 2400,
    ram_total_mb: int = 8192,
    ram_available_mb: int = 4096,
    delay_multiplier: float = 0.0,
    verify_settle_ms: int = 0,
    notes: str = "",
) -> str:
    """Save or update a client computer's hardware specifications and timing profile in client_specs/."""
    payload: dict = {
        "computerName": computer_name,
        "ipAddress": ip_address,
        "cpu": {"model": cpu_model, "cores": cpu_cores, "clockMhz": cpu_clock_mhz},
        "memory": {"totalMb": ram_total_mb, "availableMb": ram_available_mb},
        "notes": notes,
    }
    if delay_multiplier > 0 or verify_settle_ms > 0:
        mult = delay_multiplier if delay_multiplier > 0 else 1.0
        payload["timingProfile"] = {
            "delayMultiplier": mult,
            "minEventGapMs": max(100, int(150 * mult)),
            "verifySettleMs": verify_settle_ms if verify_settle_ms > 0 else max(500, int(800 * mult)),
            "verifyTimeoutMs": max(10000, int(20000 * mult)),
        }
    res = api_call("POST", "/api/specs", payload)
    return json.dumps(res, indent=2)


@mcp.tool()
def octom_screenshot(ip: str):
    """Capture and return the latest screen frame (JPEG) for a client (auto-attaches headless capture)."""
    cap_res = api_call("POST", "/api/capture", {"client": ip, "action": "attach"})
    frame_path_str = cap_res.get("framePath") if isinstance(cap_res, dict) else None
    path = Path(frame_path_str) if frame_path_str else (STATE / "frames" / (safe_name(ip) + ".jpg"))

    import time
    for _ in range(15):
        if path.exists() and path.stat().st_size > 0:
            break
        time.sleep(0.1)

    if not path.exists():
        return f"Attached capture for {ip}, waiting for first frame at {path}."
    raw = path.read_bytes()
    return [
        ImageContent(type="image", data=base64.b64encode(raw).decode(), mimeType="image/jpeg"),
        TextContent(type="text", text=f"Live frame for {ip} ({len(raw)} bytes)."),
    ]


@mcp.tool()
def octom_run_sequence(
    sequence_json_or_path: str,
    targets: str = "all",
    auto_adjust_timing: bool = True,
    canary: bool = False,
    max_failure_rate: float = 0.15,
    dry_run: bool = False,
) -> str:
    """Validate, adapt timing using client_specs/ hardware profiles, and dispatch a sequence."""
    seq_file = Path(sequence_json_or_path)
    if seq_file.exists():
        raw_text = seq_file.read_text(encoding="utf-8")
    else:
        raw_text = sequence_json_or_path

    try:
        payload = json.loads(raw_text)
    except Exception as e:
        return f"rejected: not valid JSON ({e})"

    seq = payload.get("sequence") if isinstance(payload, dict) else payload
    _, summary, warnings, errors = validate_sequence(seq)
    if errors:
        return "rejected:\n- " + "\n- ".join(errors)

    body: dict = {
        "sequence": raw_text,
        "targets": targets,
        "autoAdjustTiming": auto_adjust_timing,
        "dryRun": dry_run,
    }
    if canary:
        body["canary"] = {
            "enabled": True,
            "perTierCount": 1,
            "maxFailureRate": max(0.01, min(1.0, float(max_failure_rate))),
            "abortOnCanaryFail": True,
        }

    res = api_call("POST", "/api/run", body)
    res["validationSummary"] = summary
    res["validationWarnings"] = warnings
    return json.dumps(res, indent=2)


@mcp.tool()
def octom_dry_run_sequence(
    sequence_json_or_path: str,
    targets: str = "all",
) -> str:
    """Evaluate locate, anchor, and verify gates without injecting input, returning annotated preview frames."""
    return octom_run_sequence(
        sequence_json_or_path=sequence_json_or_path,
        targets=targets,
        auto_adjust_timing=True,
        canary=False,
        dry_run=True,
    )


@mcp.tool()
def octom_adjust_sequence_timing(
    sequence_file_path: str,
    order: int = -1,
    event_time_ms: int = -1,
    verify_settle_ms: int = -1,
    retry_delay_ms: int = -1,
) -> str:
    """Adjust timing (event delay `time` or verify/locate `settleMs`) in a serialized sequence JSON file."""
    p = Path(sequence_file_path)
    if not p.exists():
        return json.dumps({"ok": False, "error": f"File not found: {sequence_file_path}"})
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return json.dumps({"ok": False, "error": f"Invalid JSON in {sequence_file_path}: {e}"})
    except OSError as e:
        return json.dumps({"ok": False, "error": f"Failed to read {sequence_file_path}: {e}"})

    if isinstance(data, dict):
        if "sequence" not in data or not isinstance(data["sequence"], list):
            return json.dumps({"ok": False, "error": f"JSON object in {sequence_file_path} is missing a 'sequence' array"})
        nodes = data["sequence"]
    elif isinstance(data, list):
        nodes = data
    else:
        return json.dumps({"ok": False, "error": f"Sequence JSON in {sequence_file_path} must be a list or an object with a 'sequence' array"})

    changes = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        if order >= 0 and n.get("order") != order:
            continue
        t = n.get("type")
        if t in ("mouse_event", "keyboard_event") and event_time_ms >= 0:
            old = n.get("time", 0)
            n["time"] = event_time_ms
            changes.append(f"order {n.get('order')} {t}.time: {old} -> {event_time_ms}ms")
        elif t in ("verify", "locate"):
            if verify_settle_ms >= 0:
                old = n.get("settleMs", 800)
                n["settleMs"] = verify_settle_ms
                changes.append(f"order {n.get('order')} {t}.settleMs: {old} -> {verify_settle_ms}ms")
            if retry_delay_ms >= 0:
                old = n.get("retryDelayMs", 1000)
                n["retryDelayMs"] = retry_delay_ms
                changes.append(f"order {n.get('order')} {t}.retryDelayMs: {old} -> {retry_delay_ms}ms")
    try:
        _atomic_write_text(p, json.dumps(data, indent=2))
    except OSError as e:
        return json.dumps({"ok": False, "error": f"Failed to write {sequence_file_path}: {e}"})
    return json.dumps({"ok": True, "file": str(p.resolve()), "changes": changes}, indent=2)


@mcp.tool()
def octom_list_interventions() -> str:
    """List verification checkpoint interventions (including screenshot path and client hardware specs)."""
    res = api_call("GET", "/api/interventions")
    return json.dumps(res, indent=2)


@mcp.tool()
def octom_resolve_intervention(
    intervention_id: str,
    decision: str = "abort",
    adjust_event_time_ms: int = -1,
    adjust_verify_settle_ms: int = -1,
    recovery_patch_json: str = "",
    promote_to_sequence: bool = False,
) -> str:
    """Resolve a verification checkpoint intervention (`continue` or `abort`) and optionally adjust/compile recovery."""
    norm_decision = decision.strip().lower() if isinstance(decision, str) else ""
    if norm_decision not in ("continue", "abort"):
        return json.dumps(
            {
                "ok": False,
                "error": f"Invalid decision {decision!r}: must be 'continue' or 'abort'",
            },
            indent=2,
        )
    body: dict = {
        "interventionId": intervention_id,
        "decision": norm_decision,
        "adjustEventTimeMs": adjust_event_time_ms,
        "adjustVerifySettleMs": adjust_verify_settle_ms,
        "promoteToSequence": bool(promote_to_sequence),
        "actor": "mcp_agent",
    }
    if recovery_patch_json.strip():
        try:
            body["recoveryPatch"] = json.loads(recovery_patch_json)
        except Exception as e:
            return json.dumps({"ok": False, "error": f"Invalid recovery_patch_json: {e}"}, indent=2)
    res = api_call("POST", "/api/intervene", body)
    return json.dumps(res, indent=2)


@mcp.tool()
def octom_run_status(run_id: str = "") -> str:
    """Query recent run sessions and verification checkpoint history."""
    if run_id.strip():
        live_state = api_call("GET", f"/api/run-state?runIds={urllib.parse.quote(run_id.strip())}")
        if live_state.get("ok"):
            return json.dumps(live_state, indent=2)
    live = api_call("GET", "/api/status?limit=20")
    if live.get("ok") or "runs" in live:
        return json.dumps(live, indent=2)
    return json.dumps({"ok": False, "error": "OCTOM-AI server not reachable"})


@mcp.tool()
def octom_abort(target: str = "all") -> str:
    """Emergency kill-switch: immediately abort in-flight replay on a specific client or all clients."""
    res = api_call("POST", "/api/abort", {"target": target.strip() or "all"})
    return json.dumps(res, indent=2)


@mcp.tool()
def octom_ask(prompt: str) -> str:
    """Send a natural-language instruction to the OCTOM-AI prompt interpreter."""
    cleaned = prompt.strip()
    if not cleaned:
        return json.dumps({"ok": False, "error": "Prompt cannot be empty"})
    res = api_call("POST", "/api/prompt", {"prompt": cleaned})
    return json.dumps(res, indent=2)


def main() -> None:
    global STATE, SPECS_DIR, API_BASE
    ap = argparse.ArgumentParser(description="OCTOM-AI v2.0 MCP stdio bridge")
    ap.add_argument("--state-dir", default="./agent_state")
    ap.add_argument("--specs-dir", default="./client_specs")
    ap.add_argument("--api-base", default=os.environ.get("OCTOM_API_BASE", "http://127.0.0.1:9004"))
    ap.add_argument(
        "--print-skill",
        action="store_true",
        help="Print the bundled OCTOM-AI AgentSkill (SKILL.md) to stdout and exit.",
    )
    ap.add_argument(
        "--install-skill",
        metavar="DIR",
        default="",
        help="Copy the bundled SKILL.md and references/ into DIR (e.g. ~/.hermes/skills/octom-ai) and exit.",
    )
    args = ap.parse_args()

    skill_root = Path(__file__).resolve().parent / "skill_data"
    if args.print_skill:
        print((skill_root / "SKILL.md").read_text(encoding="utf-8"))
        return
    if args.install_skill:
        import shutil
        dest = Path(args.install_skill).expanduser().resolve()
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(skill_root / "SKILL.md", dest / "SKILL.md")
        refs_src = skill_root / "references"
        refs_dst = dest / "references"
        if refs_src.is_dir():
            shutil.copytree(refs_src, refs_dst, dirs_exist_ok=True)
        print(f"Installed OCTOM-AI SKILL.md and references to {dest}")
        return

    STATE = Path(args.state_dir)
    SPECS_DIR = Path(args.specs_dir)
    API_BASE = args.api_base.rstrip("/")
    mcp.run()


if __name__ == "__main__":
    main()
