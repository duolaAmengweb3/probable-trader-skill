"""Safety layer: dry-run, confirmation, secret masking, action result envelope."""

import json
import re
import sys
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


@dataclass
class ActionResult:
    success: bool
    action: str
    data: Any = None
    error: Optional[str] = None
    dry_run: bool = False
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, default=str)


# Patterns that look like private keys or secrets
_SECRET_PATTERNS = [
    re.compile(r"0x[0-9a-fA-F]{64}"),          # Hex private key
    re.compile(r"[0-9a-fA-F]{64}"),             # Hex private key without 0x
    re.compile(r"(?i)(api[_-]?key|secret|passphrase|password|private[_-]?key)\s*[:=]\s*\S+"),
]


def mask_secrets(text: str) -> str:
    """Redact private keys and secrets from text."""
    result = text
    for pat in _SECRET_PATTERNS:
        result = pat.sub("***REDACTED***", result)
    return result


def require_confirm(action_name: str, details: dict, confirmed: bool, dry_run: bool) -> Optional[ActionResult]:
    """Check if action is confirmed. Returns ActionResult if blocked, None if OK."""
    if dry_run:
        return ActionResult(
            success=True,
            action=action_name,
            data=details,
            dry_run=True,
        )
    if not confirmed:
        return ActionResult(
            success=False,
            action=action_name,
            error=f"Action '{action_name}' requires --confirm flag. Use --dry-run to preview.",
            data=details,
            dry_run=False,
        )
    return None  # Proceed


def output_result(result: ActionResult, json_mode: bool = False):
    """Print ActionResult to stdout."""
    if json_mode:
        print(result.to_json())
    else:
        status = "OK" if result.success else "FAILED"
        dry = " [DRY-RUN]" if result.dry_run else ""
        print(f"[{status}]{dry} {result.action}")
        if result.error:
            print(f"  Error: {result.error}")
        if result.data:
            print(json.dumps(result.data, indent=2, default=str))
