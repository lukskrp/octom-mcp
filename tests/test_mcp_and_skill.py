"""Unit tests for OCTOM-AI MCP bridge validation, tools, and AgentSkills SKILL.md."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

MCP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MCP_DIR))

import server as root_server  # noqa: E402
from octom_mcp import server as octom_mcp  # noqa: E402


class TestSkillFrontmatter(unittest.TestCase):
    def test_agentskills_frontmatter_valid(self) -> None:
        skill_path = MCP_DIR / "skills" / "octom-ai" / "SKILL.md"
        self.assertTrue(skill_path.is_file(), f"Missing {skill_path}")
        text = skill_path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"), "SKILL.md must begin with YAML frontmatter")
        m = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
        self.assertIsNotNone(m, "SKILL.md frontmatter closing delimiter missing")
        fm = m.group(1)
        self.assertIn("name: octom-ai", fm)
        self.assertIn("description:", fm)
        self.assertIn("hermes:", fm)
        self.assertIn("openclaw:", fm)
        # Directory name must match skill name per agentskills.io
        self.assertEqual(skill_path.parent.name, "octom-ai")

        # Reference files exist
        for ref in ("sequence-schema.md", "orchestrator-setup.md", "intervention-playbook.md"):
            self.assertTrue((skill_path.parent / "references" / ref).is_file(), f"Missing ref {ref}")


class TestSequenceValidation(unittest.TestCase):
    def test_valid_paired_sequence_has_no_warnings_or_errors(self) -> None:
        seq = [
            {"type": "mouse_event", "order": 1, "time": 100, "x": 10, "y": 20, "mouseButton": 513, "scrollDelta": 0, "mstate": "down"},
            {"type": "mouse_event", "order": 2, "time": 150, "x": 10, "y": 20, "mouseButton": 514, "scrollDelta": 0, "mstate": "up"},
            {"type": "keyboard_event", "order": 3, "time": 40, "keyCode": 65, "kstate": "keydown"},
            {"type": "keyboard_event", "order": 4, "time": 40, "keyCode": 65, "kstate": "keyup"},
            {"type": "wait_settled", "order": 5, "label": "Paint"},
            {"type": "barrier", "order": 6, "label": "Sync"},
        ]
        _, summary, warnings, errors = octom_mcp.validate_sequence(seq)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(summary["nodes"], 6)

    def test_detects_unpaired_key_and_mouse_and_braces(self) -> None:
        seq = [
            {"type": "mouse_event", "order": 2, "time": 100, "x": 10, "y": 20, "mouseButton": 513, "scrollDelta": 0, "mstate": "down"},
            {"type": "keyboard_event", "order": 1, "time": 40, "keyCode": 17, "kstate": "keydown"},
            {"type": "verify", "order": 3, "label": "Bad {brace}", "ocrCondition": "OK"},
        ]
        _, _, warnings, errors = octom_mcp.validate_sequence(seq)
        self.assertEqual(errors, [])
        joined = "\n".join(warnings)
        self.assertIn("unpaired keydown for keyCode 17", joined)
        self.assertIn("unpaired mouse down 513", joined)
        self.assertIn("contains braces", joined)
        self.assertIn("decreases after", joined)


class TestNewTools(unittest.TestCase):
    def test_octom_abort_and_ask(self) -> None:
        with mock.patch.object(octom_mcp, "api_call", return_value={"ok": True, "aborted": "all"}) as m:
            out = json.loads(octom_mcp.octom_abort("all"))
            self.assertTrue(out["ok"])
            m.assert_called_once_with("POST", "/api/abort", {"target": "all"})

        with mock.patch.object(octom_mcp, "api_call", return_value={"ok": True, "reply": "done"}) as m:
            out = json.loads(octom_mcp.octom_ask("list clients"))
            self.assertTrue(out["ok"])
            m.assert_called_once_with("POST", "/api/prompt", {"prompt": "list clients"})

    def test_root_server_entrypoint_exposes_main(self) -> None:
        self.assertTrue(callable(root_server.main))

    def test_bundled_wheel_skill_data_matches_repo_skill(self) -> None:
        repo_skill = (MCP_DIR / "skills" / "octom-ai" / "SKILL.md").read_text(encoding="utf-8")
        wheel_skill = (MCP_DIR / "octom_mcp" / "skill_data" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(repo_skill, wheel_skill)
        for ref in ("sequence-schema.md", "orchestrator-setup.md", "intervention-playbook.md"):
            self.assertTrue((MCP_DIR / "octom_mcp" / "skill_data" / "references" / ref).is_file())


if __name__ == "__main__":
    unittest.main()
