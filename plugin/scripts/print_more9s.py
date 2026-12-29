#!/usr/bin/env python3
"""Prints the make-more9s skill and where it is, for a subagent to follow. A subagent can't
start that skill itself, and its path changes with each version of the more9s plugin."""
import json
import os
from pathlib import Path

plugins = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "plugins"
try:
    installed = json.loads((plugins / "installed_plugins.json").read_text())["plugins"]
except (OSError, ValueError, KeyError):
    installed = {}
for name, copies in installed.items():
    for copy in copies if name.startswith("more9s@") else []:
        skill = Path(copy.get("installPath", "")) / "skills" / "make-more9s" / "SKILL.md"
        if skill.is_file():
            print(f"The file {skill}. Paths in it are relative to {skill.parent}.\n\n{skill.read_text()}")
            raise SystemExit
print("The more9s plugin isn't installed here. Go on without it, and say so in your report.")
