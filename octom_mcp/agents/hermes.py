"""Hermes delivery profile (default agent).

File handoff always works. If AgentEndpoint is set (your Hermes sidecar
URL), the task package is additionally POSTed as JSON to
<endpoint>/tasks. That contract is deliberately tiny
({task_id, prompt, targets, files}) — confirm it against your Hermes build;
file handoff keeps working regardless of the endpoint.
"""
from __future__ import annotations

import json
import urllib.request

from .base import FileProfile


class HermesProfile(FileProfile):
    name = "hermes"

    def send_task(self, task: dict) -> str:
        task_id = super().send_task(task)
        if self.endpoint:
            payload = json.dumps({
                "task_id": task_id,
                "prompt": task.get("prompt", ""),
                "targets": task.get("targets", []),
                "files": task.get("files", {}),
            }).encode()
            req = urllib.request.Request(
                self.endpoint.rstrip("/") + "/tasks", data=payload,
                headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    resp.read()
            except Exception as e:  # noqa: BLE001 - delivery is best-effort
                print("hermes endpoint POST failed (file handoff intact): %s" % e)
        return task_id
