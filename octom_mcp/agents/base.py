"""Agent profiles: modular handoff to Hermes / OpenClaw / future agents.

Design: the task package (prompt + targets + screenshots + schema pointer)
is ALWAYS written to the outbox as files — every agent can consume that, so
file handoff is the universal baseline. Profiles add per-agent delivery on
top (e.g. an HTTP endpoint) behind one interface, so supporting a new agent
means adding one small file here, never touching server.py.
"""
from __future__ import annotations

import json
from pathlib import Path


class AgentProfile:
    """One delivery target for task packages. Subclass per agent."""

    name = "base"

    def __init__(self, outbox: Path, endpoint: str = ""):
        self.outbox = outbox
        self.endpoint = endpoint.strip()

    def send_task(self, task: dict) -> str:
        """Persist + deliver a task package. Returns a handle (task id)."""
        raise NotImplementedError

    def describe(self) -> str:
        return self.name


class FileProfile(AgentProfile):
    """Universal file handoff: task.json (+prompt.md) into outbox/<id>/."""

    name = "file"

    def send_task(self, task: dict) -> str:
        task_id = str(task.get("id", "task"))
        dest = self.outbox / task_id
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "task.json").write_text(
            json.dumps(task, indent=1), encoding="utf-8")
        prompt = task.get("prompt", "")
        if prompt:
            (dest / "prompt.md").write_text(str(prompt), encoding="utf-8")
        return task_id
