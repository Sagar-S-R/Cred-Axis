"""
Centralized audit logger for CredAxis.

Produces structured JSON audit records for every significant domain event.
These are:
  * Separate from application logs.
  * Suitable for compliance, debugging, and presentation.
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any


_audit_logger = logging.getLogger("credaxis.audit")
if not _audit_logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _audit_logger.addHandler(_handler)
    _audit_logger.setLevel(logging.INFO)
    _audit_logger.propagate = False


def audit_log(
    action: str,
    application_id: str | None = None,
    version_number: int | None = None,
    context: dict[str, Any] | None = None,
) -> None:
    """
    Emit a structured audit log entry.

    Args:
        action: Uppercase snake_case event name, e.g. 'VERSION_APPROVED'.
        application_id: The application this event relates to.
        version_number: Optional version number context.
        context: Any additional structured key-value data.
    """
    record: dict[str, Any] = {
        "audit": True,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
    }
    if application_id:
        record["application_id"] = application_id
    if version_number is not None:
        record["version_number"] = version_number
    if context:
        record["context"] = context

    _audit_logger.info(json.dumps(record))
