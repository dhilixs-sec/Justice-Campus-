"""Authorized administrator grievance management, analytics, escalation, and audit endpoints."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from backend.config import ALLOWED_STATUS_TRANSITIONS, COMPLAINT_CATEGORIES, COMPLAINT_STATUSES
from backend.database import get_db
from backend.models import (
    AuditLog,
    AuthorityDepartment,
    Complaint,
    ComplaintTimeline,
    User,
)
from backend.routers.complaints import _find_complaint_by_ref, serialize_complaint
from backend.schemas import (
    AdminAssignRequest,
    AdminEscalateRequest,
    AdminStatusUpdateRequest,
    UnmaskRequest,
)
from backend.security import (
    get_client_ip,
    log_audit,
    require_admin,
    require_super_admin,
    verify_complaint_access,
)
from backend.services.escalation import check_auto_escalation_reason, compute_sla_info
from backend.services.notifications import create_notification
from backend.services.reports import build_complaints_csv

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _scoped_query(db: Session, admin: User):
    q = db.query(Complaint).options(
        joinedload(Complaint.student),
        joinedload(Complaint.assigned_authority),
        joinedload(Complaint.evidence_files),
    )
    if admin.admin_scope != "super_admin":
        if admin.department_id is None:
            return q.filter(Complaint.id == -1)
        q = q.filter(Complaint.assigned_authority_id == admin.department_id)
    return q


@router.get("/authorities")
def list_authorities(current_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    depts = db.query(AuthorityDepartment).order_by(AuthorityDepartment.name.asc()).all()
    counts = Counter(
        c.assigned_authority_id
        for c in db.query(Complaint.assigned_authority_id, Complaint.status)
        .filter(Complaint.status.notin_(["Resolved", "Closed"]))
        .all()
        if c.assigned_authority_id
    )
    return {
        "authorities": [
            {
                "id": d.id,
                "name": d.name,
                "code": d.code,
                "description": d.description,
                "handles_categories": [x.strip() for x in d.handles_categories.split(",") if x.strip()],
                "email": d.email,
                "active_cases": counts.get(d.id, 0),
            }
            for d in depts
        ]
    }


@router.get("/complaints")
def admin_list_complaints(
    q: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    escalated_only: bool = Query(default=False),
    overdue_only: bool = Query(default=False),
    source: Optional[str] = Query(default=None),  # "real" | "demo" | None
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = _scoped_query(db, current_admin)
    if category:
        query = query.filter(Complaint.category == category)
    if status_filter:
        if status_filter == "Pending":
            query = query.filter(Complaint.status.notin_(["Resolved", "Closed"]))
        elif status_filter == "Completed":
            query = query.filter(Complaint.status.in_(["Resolved", "Closed"]))
        else:
            query = query.filter(Complaint.status == status_filter)
    if priority:
        query = query.filter(Complaint.priority == priority)
    if escalated_only:
        query = query.filter(Complaint.is_escalated.is_(True))
    if source == "real":
        query = query.filter(Complaint.is_demo.is_(False))
    elif source == "demo":
        query = query.filter(Complaint.is_demo.is_(True))
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Complaint.complaint_code.ilike(term),
                Complaint.title.ilike(term),
                Complaint.location.ilike(term),
            )
        )

    rows = query.order_by(desc(Complaint.is_escalated), desc(Complaint.created_at)).all()
    if overdue_only:
        rows = [c for c in rows if compute_sla_info(c)["is_overdue"]]

    return {
        "complaints": [serialize_complaint(c, current_admin, include_details=False) for c in rows],
        "scope": current_admin.admin_scope,
    }


@router.get("/analytics")
def admin_analytics(current_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = _scoped_query(db, current_admin).all()

    by_status = {s: 0 for s in COMPLAINT_STATUSES}
    by_category = {cat: 0 for cat in COMPLAINT_CATEGORIES}
    by_priority = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
    by_month = defaultdict(lambda: {"total": 0, "resolved": 0})
    by_authority = Counter()

    overdue_count = 0
    escalated_count = 0
    demo_count = 0
    resolution_hours_list = []

    for c in rows:
        by_status[c.status] = by_status.get(c.status, 0) + 1
        by_category[c.category] = by_category.get(c.category, 0) + 1
        by_priority[c.priority] = by_priority.get(c.priority, 0) + 1
        if c.is_demo:
            demo_count += 1
        if c.is_escalated and c.status not in {"Resolved", "Closed"}:
            escalated_count += 1
        if compute_sla_info(c)["is_overdue"]:
            overdue_count += 1

        month_key = c.created_at.strftime("%Y-%m") if c.created_at else "Unknown"
        by_month[month_key]["total"] += 1
        if c.status in {"Resolved", "Closed"}:
            by_month[month_key]["resolved"] += 1

        auth_name = c.assigned_authority.name if c.assigned_authority else "Unassigned"
        by_authority[auth_name] += 1

        if c.resolved_at and c.created_at:
            diff_h = (c.resolved_at - c.created_at).total_seconds() / 3600.0
            if diff_h >= 0:
                resolution_hours_list.append(diff_h)

    total = len(rows)
    resolved_total = by_status["Resolved"] + by_status["Closed"]
    pending_total = total - resolved_total
    avg_resolution_hours = (
        round(sum(resolution_hours_list) / len(resolution_hours_list), 1)
        if resolution_hours_list
        else 0.0
    )

    monthly_series = [
        {"month": m, "total": v["total"], "resolved": v["resolved"]}
        for m, v in sorted(by_month.items())[-6:]
    ]

    return {
        "summary": {
            "total": total,
            "pending": pending_total,
            "resolved": resolved_total,
            "escalated": escalated_count,
            "overdue": overdue_count,
            "demo_count": demo_count,
            "real_count": total - demo_count,
            "resolution_rate_pct": round((resolved_total / total) * 100, 1) if total else 0.0,
            "avg_resolution_hours": avg_resolution_hours,
        },
        "by_status": by_status,
        "by_category": by_category,
        "by_priority": by_priority,
        "monthly_trend": monthly_series,
        "by_authority": [{"name": k, "count": v} for k, v in by_authority.most_common()],
    }


@router.post("/complaints/{complaint_ref}/assign")
def assign_complaint(
    complaint_ref: str,
    payload: AdminAssignRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    complaint = _find_complaint_by_ref(db, complaint_ref)
    verify_complaint_access(current_admin, complaint)

    # Department admins can only re-assign if they are super_admin; dept admins stay within their cell
    if current_admin.admin_scope != "super_admin" and payload.authority_id != current_admin.department_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Chief Grievance Officer can reassign a complaint to another department.",
        )

    dept = db.query(AuthorityDepartment).filter(AuthorityDepartment.id == payload.authority_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Authority department not found.")

    complaint.assigned_authority_id = dept.id
    complaint.updated_at = datetime.now(timezone.utc)
    note = payload.note.strip() if payload.note else f"Assigned to {dept.name}."

    db.add(
        ComplaintTimeline(
            complaint_id=complaint.id,
            actor_user_id=current_admin.id,
            actor_label=f"{current_admin.full_name} ({current_admin.admin_scope.replace('_', ' ').title()})",
            actor_role="admin",
            status=complaint.status,
            action_title=f"Assigned to {dept.name}",
            note=note,
            is_internal=False,
        )
    )

    create_notification(
        db,
        user_id=complaint.student_id,
        title=f"Case Assigned: {complaint.complaint_code}",
        message=f"Your complaint has been assigned to {dept.name}.",
        kind="assignment",
        complaint_code=complaint.complaint_code,
    )

    # Notify admins of target dept
    dept_admins = (
        db.query(User)
        .filter(User.role == "admin", User.department_id == dept.id, User.is_active.is_(True))
        .all()
    )
    for da in dept_admins:
        if da.id != current_admin.id:
            create_notification(
                db,
                user_id=da.id,
                title=f"Assigned to Your Cell: {complaint.complaint_code}",
                message=f"{complaint.title} ({complaint.category}, {complaint.priority}).",
                kind="assignment",
                complaint_code=complaint.complaint_code,
            )

    log_audit(
        db,
        action="COMPLAINT_ASSIGNED",
        user=current_admin,
        target_type="complaint",
        target_id=complaint.complaint_code,
        details=f"Assigned to authority={dept.code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    updated = _find_complaint_by_ref(db, complaint.complaint_code)
    return {"complaint": serialize_complaint(updated, current_admin, include_details=True)}


@router.patch("/complaints/{complaint_ref}/status")
def update_complaint_status(
    complaint_ref: str,
    payload: AdminStatusUpdateRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    complaint = _find_complaint_by_ref(db, complaint_ref)
    verify_complaint_access(current_admin, complaint)

    now = datetime.now(timezone.utc)
    old_status = complaint.status
    new_status = payload.status

    if new_status != old_status:
        allowed_next = ALLOWED_STATUS_TRANSITIONS.get(old_status, set())
        if new_status not in allowed_next:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot transition directly from '{old_status}' to '{new_status}'.",
            )
        complaint.status = new_status
        complaint.status_updated_at = now
        if new_status == "Resolved":
            complaint.resolved_at = now
            complaint.is_escalated = False
        if new_status == "Closed":
            if not complaint.resolved_at:
                complaint.resolved_at = now
            complaint.closed_at = now
            complaint.is_escalated = False

    if payload.priority:
        complaint.priority = payload.priority
    if payload.resolution_notes is not None and payload.resolution_notes.strip():
        complaint.resolution_notes = payload.resolution_notes.strip()
    complaint.updated_at = now

    title = payload.action_title.strip() if payload.action_title else (
        f"Status updated to {new_status}" if new_status != old_status else "Authority Action Recorded"
    )
    note_text = payload.note.strip() or (payload.resolution_notes or "").strip() or f"Moved from {old_status} to {new_status}."

    db.add(
        ComplaintTimeline(
            complaint_id=complaint.id,
            actor_user_id=current_admin.id,
            actor_label=current_admin.full_name,
            actor_role="admin",
            status=complaint.status,
            action_title=title,
            note=note_text,
            is_internal=payload.is_internal,
            created_at=now,
        )
    )

    if not payload.is_internal:
        create_notification(
            db,
            user_id=complaint.student_id,
            title=f"Update on {complaint.complaint_code}: {complaint.status}",
            message=title if len(title) < 120 else f"Status is now {complaint.status}.",
            kind="status",
            complaint_code=complaint.complaint_code,
        )

    log_audit(
        db,
        action="COMPLAINT_STATUS_UPDATED",
        user=current_admin,
        target_type="complaint",
        target_id=complaint.complaint_code,
        details=f"{old_status} -> {new_status}; internal={payload.is_internal}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    updated = _find_complaint_by_ref(db, complaint.complaint_code)
    return {"complaint": serialize_complaint(updated, current_admin, include_details=True)}


@router.post("/complaints/{complaint_ref}/escalate")
def escalate_complaint(
    complaint_ref: str,
    payload: AdminEscalateRequest,
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    complaint = _find_complaint_by_ref(db, complaint_ref)
    verify_complaint_access(current_admin, complaint)
    if complaint.status in {"Resolved", "Closed"}:
        raise HTTPException(status_code=400, detail="Resolved or closed complaints cannot be escalated.")

    now = datetime.now(timezone.utc)
    complaint.is_escalated = True
    complaint.escalation_reason = payload.reason.strip()
    complaint.escalated_at = now
    if complaint.priority in {"Low", "Medium"}:
        complaint.priority = "High"
    complaint.updated_at = now

    db.add(
        ComplaintTimeline(
            complaint_id=complaint.id,
            actor_user_id=current_admin.id,
            actor_label=current_admin.full_name,
            actor_role="admin",
            status=complaint.status,
            action_title="Complaint Escalated",
            note=payload.reason.strip(),
            is_internal=False,
            created_at=now,
        )
    )

    create_notification(
        db,
        user_id=complaint.student_id,
        title=f"Priority Escalation: {complaint.complaint_code}",
        message="Your complaint has been escalated for expedited review by senior campus authorities.",
        kind="escalation",
        complaint_code=complaint.complaint_code,
    )

    supers = db.query(User).filter(User.role == "admin", User.admin_scope == "super_admin", User.is_active.is_(True)).all()
    for s in supers:
        create_notification(
            db,
            user_id=s.id,
            title=f"ESCALATED: {complaint.complaint_code}",
            message=f"Reason: {payload.reason.strip()[:160]}",
            kind="escalation",
            complaint_code=complaint.complaint_code,
        )

    log_audit(
        db,
        action="COMPLAINT_ESCALATED",
        user=current_admin,
        target_type="complaint",
        target_id=complaint.complaint_code,
        details=payload.reason.strip()[:240],
        ip_address=get_client_ip(request),
    )
    db.commit()
    updated = _find_complaint_by_ref(db, complaint.complaint_code)
    return {"complaint": serialize_complaint(updated, current_admin, include_details=True)}


@router.post("/escalations/run-check")
def run_escalation_reminders(
    request: Request,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Scan open complaints for SLA breaches and notify Chief Grievance Officer."""
    rows = (
        _scoped_query(db, current_admin)
        .filter(Complaint.status.notin_(["Resolved", "Closed"]))
        .all()
    )
    newly_flagged = []
    now = datetime.now(timezone.utc)
    for c in rows:
        is_overdue, reason = check_auto_escalation_reason(c)
        if is_overdue and not c.is_escalated:
            c.is_escalated = True
            c.escalation_reason = reason
            c.escalated_at = now
            db.add(
                ComplaintTimeline(
                    complaint_id=c.id,
                    actor_user_id=None,
                    actor_label="SLA Monitor (System)",
                    actor_role="system",
                    status=c.status,
                    action_title="SLA Delay Reminder — Auto-Escalated",
                    note=reason,
                    is_internal=False,
                    created_at=now,
                )
            )
            newly_flagged.append(c.complaint_code)

    if newly_flagged:
        supers = db.query(User).filter(User.role == "admin", User.admin_scope == "super_admin", User.is_active.is_(True)).all()
        for s in supers:
            create_notification(
                db,
                user_id=s.id,
                title=f"SLA Reminder: {len(newly_flagged)} Overdue Case(s)",
                message=f"Auto-escalated for review: {', '.join(newly_flagged[:6])}.",
                kind="escalation",
            )
        log_audit(
            db,
            action="SLA_AUTO_ESCALATION_RUN",
            user=current_admin,
            target_type="system",
            target_id="sla",
            details=f"Flagged: {', '.join(newly_flagged)}",
            ip_address=get_client_ip(request),
        )
        db.commit()

    return {
        "checked": len(rows),
        "newly_escalated": newly_flagged,
        "message": (
            f"Flagged {len(newly_flagged)} overdue complaint(s) for escalation."
            if newly_flagged
            else "All open complaints are within SLA or already escalated."
        ),
    }


@router.post("/complaints/{complaint_ref}/unmask")
def unmask_anonymous_reporter(
    complaint_ref: str,
    payload: UnmaskRequest,
    request: Request,
    current_admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    """Chief Grievance Officer ONLY: audited identity access for legally required cases."""
    complaint = _find_complaint_by_ref(db, complaint_ref)
    if not complaint.is_anonymous:
        raise HTTPException(status_code=400, detail="This complaint was not submitted anonymously.")

    log_audit(
        db,
        action="ANONYMOUS_IDENTITY_UNMASKED",
        user=current_admin,
        target_type="complaint",
        target_id=complaint.complaint_code,
        details=f"Justification: {payload.justification.strip()}",
        ip_address=get_client_ip(request),
    )
    db.commit()

    st = complaint.student
    return {
        "complaint_code": complaint.complaint_code,
        "reporter": {
            "name": st.full_name,
            "register_number": st.register_number,
            "email": st.email,
            "academic_dept": st.academic_dept,
            "year_of_study": st.year_of_study,
            "phone": st.phone or "",
        },
        "notice": "This unmask action has been permanently recorded in the governance audit log.",
    }


@router.get("/export/csv", response_class=PlainTextResponse)
def export_csv(
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = _scoped_query(db, current_admin).order_by(desc(Complaint.created_at)).all()
    csv_data = build_complaints_csv(rows)
    return PlainTextResponse(
        content=csv_data,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="justice-campus-complaints.csv"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = Query(default=60, ge=1, le=200),
    current_admin: User = Depends(require_super_admin),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit).all()
    return {
        "logs": [
            {
                "id": log.id,
                "actor_email": log.actor_email,
                "actor_role": log.actor_role,
                "action": log.action,
                "target_type": log.target_type,
                "target_id": log.target_id,
                "details": log.details,
                "ip_address": log.ip_address,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ]
    }
