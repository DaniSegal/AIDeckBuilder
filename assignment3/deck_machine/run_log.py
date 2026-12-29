"""Records what happened: one JSON line per event, without message contents or keys."""

import json
from datetime import datetime, timezone
from pathlib import Path


class RunLog:
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.round = 0

    def record(
        self,
        event: str,
        *,
        tool: str | None = None,
        target: str | None = None,
        status: str | None = None,
        size: int | None = None,
        model_call: int | None = None,
        sha256: str | None = None,
        whole_file: bool | None = None,
        reason: str | None = None,
    ):
        line = {
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "round": self.round,
            "event": event,
            "tool": tool,
            "target": target,
            "status": status,
            "size": size,
            "model_call": model_call,
            "sha256": sha256,
            "whole_file": whole_file,
            "reason": reason,
        }
        with self.file_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps({name: value for name, value in line.items() if value is not None}) + "\n")
