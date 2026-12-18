"""Operator test harness for the exact c6bf2543 image and a fresh named volume."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
MODULE_PATH = ROOT / "scripts/macos/zaur_isolated_runtime.py"
spec = importlib.util.spec_from_file_location("zaur_runtime", MODULE_PATH)
if spec is None or spec.loader is None:
    raise SystemExit("runtime module unavailable")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
module.PROJECT_NAME = "zaur-macos-isolated-memory-final-c6bf2543"
sys.exit(module.main([
    *sys.argv[1:],
    "--project-root", str(ROOT),
    "--docker-context", "desktop-linux",
    "--state-dir", str(Path(__file__).resolve().parent / "state"),
]))
