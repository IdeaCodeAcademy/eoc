"""Advisory adapter for Codex's project-local command hook protocol."""

import hashlib
import json
import shlex
import sys
from pathlib import Path

NATIVE_EVENTS = {"SessionStart": "session_start", "SessionEnd": "session_end", "Stop": "after_task"}


def config(catalog_root, project, *, version=None, edition=None, revision=None):
    """Emit a configuration for review through native project/hook trust."""
    project = Path(project).resolve(strict=True)
    launcher = ["env", f"PYTHONPATH={Path(catalog_root).resolve()}", sys.executable, "-B", "-m", "eoc",
                "--root", str(Path(catalog_root).resolve()), "hooks", "codex-event", "--project", str(project)]
    for key, value in (("version", version), ("edition", edition), ("revision", revision)):
        if value:
            launcher.extend((f"--{key}", value))
    return {"description": "EOC advisory validation events for this project",
            "hooks": {event: [{"hooks": [{"type": "command", "command": shlex.join([*launcher, event]),
                                         "timeout": 3 if event == "SessionEnd" else 15}]}]
                      for event in NATIVE_EVENTS}}


def parse_input(project, expected_event, raw):
    """Accept the bounded envelope without consuming prompts or transcripts."""
    if not isinstance(raw, bytes) or len(raw) > 65536:
        raise ValueError("Codex hook input exceeds the protocol limit")
    try:
        payload = json.loads(raw)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Codex hook input must be JSON") from error
    if (not isinstance(payload, dict) or expected_event not in NATIVE_EVENTS
            or payload.get("hook_event_name") != expected_event):
        raise ValueError("unsupported or mismatched Codex hook event")
    project = Path(project).resolve(strict=True)
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not Path(cwd).is_absolute() or not Path(cwd).resolve().is_relative_to(project):
        raise ValueError("Codex hook input belongs to a different project")
    session = payload.get("session_id")
    turn = payload.get("turn_id", "")
    if not isinstance(session, str) or not 1 <= len(session) <= 200 or not isinstance(turn, str) or len(turn) > 200:
        raise ValueError("Codex hook has no valid session identity")
    identity = hashlib.sha256(f"{expected_event}\0{session}\0{turn}".encode()).hexdigest()
    return NATIVE_EVENTS[expected_event], f"codex-{identity}"
