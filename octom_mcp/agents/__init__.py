"""Agent profile registry. To support a new agent, add agents/<name>.py
with an AgentProfile subclass and register it in make_profile()."""
from pathlib import Path

from .base import AgentProfile, FileProfile
from .hermes import HermesProfile

__all__ = ["AgentProfile", "FileProfile", "HermesProfile", "make_profile"]


def make_profile(name: str, outbox: Path, endpoint: str = "") -> AgentProfile:
    """Hermes is the default profile; unknown names fall back to file handoff."""
    if (name or "").lower().startswith("hermes"):
        return HermesProfile(outbox, endpoint)
    return FileProfile(outbox, endpoint)
