"""SLA monitoring and delayed complaint escalation helpers."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional, Tuple

from backend.config import (
    SLA_IN_PROGRESS_HOURS,
    SLA_SUBMITTED_HOURS,
    SLA_UNDER_REVIEW_HOURS,
)
from backend.models import Complaint


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_sla_info(complaint: Complaint) -> dict:
    """Return SLA status, threshold hours, elapsed hours, and overdue flag."""
    if complaint.status in {"Resolved", "Closed"}:
        return {
            "is_overdue": False,
            "elapsed_hours": 0.0,
            "threshold_hours": None,
            "sla_state": "completed",
        }

    thresholds = {
        "Submitted": SLA_SUBMITTED_HOURS,
        "Under Review": SLA_UNDER_REVIEW_HOURS,
        "In Progress": SLA_IN_PROGRESS_HOURS,
    }
    threshold = thresholds.get(complaint.status, SLA_UNDER_REVIEW_HOURS)
    ref = _ensure_utc(complaint.status_updated_at) or _ensure_utc(complaint.created_at)
    now = datetime.now(timezone.utc)
    elapsed = (now - ref).total_seconds() / 3600.0 if ref else 0.0
    elapsed = max(0.0, round(elapsed, 1))

    is_overdue = elapsed >= threshold
    is_warning = not is_overdue and elapsed >= threshold * 0.75

    return {
        "is_overdue": is_overdue,
        "elapsed_hours": elapsed,
        "threshold_hours": threshold,
        "sla_state": "overdue" if is_overdue else ("due_soon" if is_warning else "on_track"),
    }


def check_auto_escalation_reason(complaint: Complaint) -> Tuple[bool, str]:
    info = compute_sla_info(complaint)
    if info["is_overdue"]:
        return (
            True,
            f"Remained in '{complaint.status}' for {info['elapsed_hours']}h (SLA limit: {info['threshold_hours']}h).",
        )
    return False, ""
