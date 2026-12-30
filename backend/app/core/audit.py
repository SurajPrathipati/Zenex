from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.modules.auth.models import AuditLog


def record_audit_event(
    db: Session,
    *,
    event: str,
    user_id: UUID | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Append a security/identity event to the audit log table."""
    entry = AuditLog(
        user_id=user_id,
        event=event,
        ip_address=ip_address,
        metadata_json=metadata,
    )
    db.add(entry)
