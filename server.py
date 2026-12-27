#!/usr/bin/env python3
"""Backward-compatible entrypoint wrapper for `python server.py`."""
from octom_mcp.server import *  # noqa: F401, F403
from octom_mcp.server import main

if __name__ == "__main__":
    main()
