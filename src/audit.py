"""Append-only audit log for operator actions."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class AuditLogger:
    """Writes action history to a JSON Lines file."""

    def __init__(self, log_path: str = "data/audit_log.jsonl"):
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, action: str, sku: str = "", details: Optional[Dict[str, Any]] = None):
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "sku": sku,
            "details": details or {},
        }
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")

    def tail(self, limit: int = 50):
        if not self.log_path.exists():
            return []
        with open(self.log_path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()[-limit:]
        events = []
        for line in lines:
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return events
