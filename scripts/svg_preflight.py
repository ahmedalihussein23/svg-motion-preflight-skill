#!/usr/bin/env python3
"""Convenience entry point for the installed SVG Motion Preflight skill."""
from pathlib import Path
import runpy

SKILL_SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "svg-motion-preflight" / "scripts" / "svg_preflight.py"
runpy.run_path(str(SKILL_SCRIPT), run_name="__main__")
