"""Claude Code Stop-hook adapter for Checkgate.

Reads Claude Code's Stop-hook JSON event from stdin and blocks premature
completion when `checkgate.json` exists in the working directory with pending
or stale required checks. Never loops when `stop_hook_active` is true, and is
a transparent no-op in directories without `checkgate.json`.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

from checkgate import Controller, PolicyError


def evaluate_stop_hook(payload, *, root=None, evidence_dir=None):
    """Return a Claude Code block response dict, or None to allow stopping."""
    if not isinstance(payload, dict):
        return None
    if payload.get("stop_hook_active") is True:
        return None

    target_root = Path(root or payload.get("cwd") or ".").resolve()
    if not (target_root / "checkgate.json").is_file():
        return None

    try:
        status = Controller(target_root, evidence_dir).status()
    except (OSError, PolicyError, ValueError) as error:
        return {
            "decision": "block",
            "reason": f"Checkgate manifest/evidence error in {target_root}: {error}",
        }

    if status.get("decision") == "complete":
        return None

    checks = status.get("checks", {})
    pending = [name for name, state in checks.items() if state != "passed"]
    missing_label = ", ".join(pending) if pending else "required checks"
    return {
        "decision": "block",
        "reason": (
            f"Checkgate verification incomplete for current file snapshot. "
            f"Pending/stale checks: {missing_label}. "
            f"Run them with checkgate_run (or `checkgate run <name>`) before finishing."
        ),
    }


def run_cli(stdin=None, stdout=None, *, root=None, evidence_dir=None):
    stream_in = sys.stdin if stdin is None else stdin
    stream_out = sys.stdout if stdout is None else stdout
    raw = stream_in.read().strip()
    try:
        payload = json.loads(raw) if raw else {}
    except ValueError:
        payload = {}

    response = evaluate_stop_hook(payload, root=root, evidence_dir=evidence_dir)
    if response is not None:
        stream_out.write(json.dumps(response, separators=(",", ":")) + "\n")
    return 0
