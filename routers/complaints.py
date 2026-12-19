"""Student & shared RBAC-protected complaint endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from backend.config import (
    ALLOW_ANONYMOUS_REPORTING,
    ANONYMOUS_ALLOWED_CATEGORIES,
    MAX_EVIDENCE_FILES,
    UPLOAD_DIR,
)
from backend.database import get_db
from backend.models import (
    AuthorityDepartment,
    Complaint,
    ComplaintCounter,
    ComplaintTimeline,
    EvidenceFile,
    User,
)
from backend.schemas import ComplaintCreateRequest, StudentFollowUpRequest
from backend.security import (
    get_client_ip,
    get_current_user,
    log_audit,
    require_student,
    save_validated_evidence,
    verify_complaint_access,
)
from backend.services.classifier import CATEGORY_TO_DEPT_CODE, suggest_category_and_priority
from backend.services.escalation import compute_sla_info
from backend.services.notifications import create_notification
from backend.services.reports import build_complaint_html_report

router = APIRouter(prefix="/api/complaints", tags=["complaints"])


def next_complaint_code(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    counter = db.query(ComplaintCounter).filter(ComplaintCounter.year == year).first()
    if not counter:
        # Bootstrap counter safely past any existing records for this year
        prefix = f"JC-{year}-"
        existing = (
            db.query(Complaint.complaint_code)
            .filter(Complaint.complaint_code.like(f"{prefix}%"))
            .all()
        )
        max_num = 0
        for (code,) in existing:
            try:
                max_num = max(max_num, int(code.split("-")[-1]))
            except ValueError:
                pass
        counter = ComplaintCounter(year=year, last_value=max_num)
        db.add(counter)
        db.flush()
    counter.last_value += 1
    db.flush()
    return f"JC-{year}-{counter.last_value:04d}"


def serialize_complaint(complaint: Complaint, viewer: User, include_details: bool = False) -> dict:
    # Determine whether student identity should be masked to this viewer
    hide_identity = False
    if complaint.is_anonymous and viewer.role == "admin":
        hide_identity = True

    sla = compute_sla_info(complaint)
    data = {
        "id": complaint.id,
        "complaint_code": complaint.complaint_code,
        "title": complaint.title,
        "category": complaint.category,
        "suggested_category": complaint.suggested_category,
        "priority": complaint.priority,
        "status": complaint.status,
        "location": complaint.location,
        "incident_date": complaint.incident_date,
        "is_anonymous": complaint.is_anonymous,
        "is_escalated": complaint.is_escalated,
        "escalation_reason": complaint.escalation_reason,
        "is_demo": complaint.is_demo,
        "assigned_authority_id": complaint.assigned_authority_id,
        "assigned_authority_name": (
            complaint.assigned_authority.name if complaint.assigned_authority else "Pending Assignment"
        ),
        "evidence_count": len(complaint.evidence_files),
        "sla": sla,
        "created_at": complaint.created_at.isoformat() if complaint.created_at else None,
        "updated_at": complaint.updated_at.isoformat() if complaint.updated_at else None,
        "resolved_at": complaint.resolved_at.isoformat() if complaint.resolved_at else None,
        "closed_at": complaint.closed_at.isoformat() if complaint.closed_at else None,
    }

    if viewer.role == "admin":
        if hide_identity:
            data["reporter"] = {
                "name": "Anonymous Reporter",
                "register_number": "Protected",
                "email": "Protected",
                "academic_dept": "Protected",
                "is_masked": True,
                "can_unmask": viewer.admin_scope == "super_admin",
            }
        else:
            st = complaint.student
            data["reporter"] = {
                "name": st.full_name,
                "register_number": st.register_number,
                "email": st.email,
                "academic_dept": st.academic_dept,
                "year_of_study": st.year_of_study,
                "phone": st.phone or "",
                "is_masked": False,
                "can_unmask": False,
            }

    if include_details:
        data["description"] = complaint.description
        data["resolution_notes"] = complaint.resolution_notes
        timeline_items = [
            t for t in complaint.timeline if (viewer.role == "admin" or not t.is_internal)
        ]
        data["timeline"] = [
            {
                "id": t.id,
                "status": t.status,
                "action_title": t.action_title,
                "note": t.note,
                "actor_label": t.actor_label,
                "actor_role": t.actor_role,
                "is_internal": t.is_internal,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in timeline_items
        ]
        data["evidence_files"] = [
            {
                "id": ev.id,
                "original_filename": ev.original_filename,
                "content_type": ev.content_type,
                "size_bytes": ev.size_bytes,
                "sha256_hash": ev.sha256_hash,
                "uploaded_at": ev.uploaded_at.isoformat() if ev.uploaded_at else None,
            }
            for ev in complaint.evidence_files
        ]
    return data


def _find_complaint_by_ref(db: Session, ref: str) -> Complaint:
    """Resolve complaint by Complaint Code (JC-YYYY-NNNN) or numeric ID."""
    q = db.query(Complaint).options(
        joinedload(Complaint.student),
        joinedload(Complaint.assigned_authority),
        joinedload(Complaint.timeline),
        joinedload(Complaint.evidence_files),
    )
    cleaned = ref.strip()
    if cleaned.isdigit():
        c = q.filter(Complaint.id == int(cleaned)).first()
    else:
        c = q.filter(Complaint.complaint_code == cleaned.upper()).first()
    if not c:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found.")
    return c


@router.get("/summary")
def student_summary(current_user: User = Depends(require_student), db: Session = Depends(get_db)):
    """Return summary stats strictly scoped to the authenticated student."""
    mine = db.query(Complaint).filter(Complaint.student_id == current_user.id).all()
    by_status = {}
    escalated = 0
    for c in mine:
        by_status[c.status] = by_status.get(c.status, 0) + 1
        if c.is_escalated and c.status not in {"Resolved", "Closed"}:
            escalated += 1
    return {
        "total": len(mine),
        "submitted": by_status.get("Submitted", 0),
        "under_review": by_status.get("Under Review", 0),
        "in_progress": by_status.get("In Progress", 0),
        "resolved": by_status.get("Resolved", 0),
        "closed": by_status.get("Closed", 0),
        "active": len([c for c in mine if c.status not in {"Resolved", "Closed"}]),
        "escalated": escalated,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_complaint(
    payload: ComplaintCreateRequest,
    request: Request,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    if payload.is_anonymous:
        if not ALLOW_ANONYMOUS_REPORTING or payload.category not in ANONYMOUS_ALLOWED_CATEGORIES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Anonymous reporting is not permitted for this category under institution policy.",
            )

    if len(payload.evidence) > MAX_EVIDENCE_FILES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You can attach at most {MAX_EVIDENCE_FILES} supporting files per complaint.",
        )

    # Validate & save evidence files before DB commit
    saved_evidence = []
    for item in payload.evidence:
        saved_evidence.append(save_validated_evidence(item.filename, item.data_base64))

    suggestion = suggest_category_and_priority(payload.title, payload.description)
    default_dept_code = CATEGORY_TO_DEPT_CODE.get(payload.category, "GENERAL")
    authority = db.query(AuthorityDepartment).filter(AuthorityDepartment.code == default_dept_code).first()

    code = next_complaint_code(db)
    now = datetime.now(timezone.utc)

    complaint = Complaint(
        complaint_code=code,
        student_id=current_user.id,
        title=payload.title.strip(),
        category=payload.category,
        suggested_category=payload.suggested_category or suggestion["suggested_category"],
        description=payload.description.strip(),
        location=(payload.location or "").strip(),
        incident_date=(payload.incident_date or "").strip() or None,
        priority=payload.priority,
        status="Submitted",
        is_anonymous=payload.is_anonymous,
        assigned_authority_id=authority.id if authority else None,
        is_demo=False,
        created_at=now,
        updated_at=now,
        status_updated_at=now,
    )
    db.add(complaint)
    db.flush()

    actor_label = "Anonymous Student" if payload.is_anonymous else current_user.full_name
    db.add(
        ComplaintTimeline(
            complaint_id=complaint.id,
            actor_user_id=current_user.id,
            actor_label=actor_label,
            actor_role="student",
            status="Submitted",
            action_title="Grievance Submitted",
            note=(
                f"Submitted under '{payload.category}'"
                + (" (anonymous mode enabled)." if payload.is_anonymous else ".")
                + (f" Auto-routed to {authority.name}." if authority else "")
            ),
            is_internal=False,
            created_at=now,
        )
    )

    for orig_name, stored_name, mime, size_bytes, digest in saved_evidence:
        db.add(
            EvidenceFile(
                complaint_id=complaint.id,
                original_filename=orig_name,
                stored_filename=stored_name,
                content_type=mime,
                size_bytes=size_bytes,
                sha256_hash=digest,
            )
        )

    create_notification(
        db,
        user_id=current_user.id,
        title=f"Complaint Registered: {code}",
        message=f"Your grievance '{complaint.title}' has been submitted and assigned ID {code}.",
        kind="status",
        complaint_code=code,
    )

    # Notify super admins and assigned department admins
    admin_filters = [User.admin_scope == "super_admin"]
    if authority:
        admin_filters.append(User.department_id == authority.id)
    admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True), or_(*admin_filters)).all()
    for admin in admins:
        create_notification(
            db,
            user_id=admin.id,
            title=f"New {payload.priority} Grievance: {code}",
            message=f"Category: {payload.category}. Routed to {authority.name if authority else 'Unassigned'}.",
            kind="assignment",
            complaint_code=code,
        )

    log_audit(
        db,
        action="COMPLAINT_CREATED",
        user=current_user,
        target_type="complaint",
        target_id=code,
        details=f"Category={payload.category}, Priority={payload.priority}, Anonymous={payload.is_anonymous}, Evidence={len(saved_evidence)}",
        ip_address=get_client_ip(request),
    )
    db.commit()

    created = _find_complaint_by_ref(db, code)
    return {
        "complaint": serialize_complaint(created, current_user, include_details=True),
        "message": f"Complaint {code} submitted successfully.",
    }


@router.get("/mine")
def list_my_complaints(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    category: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """List ONLY the authenticated student's complaints."""
    query = (
        db.query(Complaint)
        .options(joinedload(Complaint.assigned_authority), joinedload(Complaint.evidence_files))
        .filter(Complaint.student_id == current_user.id)
    )
    if status_filter:
        query = query.filter(Complaint.status == status_filter)
    if category:
        query = query.filter(Complaint.category == category)
    if q:
        term = f"%{q.strip()}%"
        query = query.filter(or_(Complaint.complaint_code.ilike(term), Complaint.title.ilike(term)))

    rows = query.order_by(desc(Complaint.created_at)).all()
    return {"complaints": [serialize_complaint(c, current_user, include_details=False) for c in rows]}


@router.get("/{complaint_ref}")
def get_complaint_detail(
    complaint_ref: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Protected detail/tracking view — verifies ownership or admin authority scope."""
    complaint = _find_complaint_by_ref(db, complaint_ref)
    verify_complaint_access(current_user, complaint)
    return {"complaint": serialize_complaint(complaint, current_user, include_details=True)}


@router.post("/{complaint_ref}/follow-up")
def add_student_followup(
    complaint_ref: str,
    payload: StudentFollowUpRequest,
    request: Request,
    current_user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    complaint = _find_complaint_by_ref(db, complaint_ref)
    verify_complaint_access(current_user, complaint)
    if complaint.status == "Closed":
        raise HTTPException(status_code=400, detail="This complaint is closed and cannot receive further updates.")

    actor_label = "Anonymous Student" if complaint.is_anonymous else current_user.full_name
    db.add(
        ComplaintTimeline(
            complaint_id=complaint.id,
            actor_user_id=current_user.id,
            actor_label=actor_label,
            actor_role="student",
            status=complaint.status,
            action_title="Student Follow-up Note",
            note=payload.note.strip(),
            is_internal=False,
        )
    )
    complaint.updated_at = datetime.now(timezone.utc)

    # Notify assigned dept / super admins
    admin_filters = [User.admin_scope == "super_admin"]
    if complaint.assigned_authority_id:
        admin_filters.append(User.department_id == complaint.assigned_authority_id)
    admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True), or_(*admin_filters)).all()
    for admin in admins:
        create_notification(
            db,
            user_id=admin.id,
            title=f"Follow-up on {complaint.complaint_code}",
            message="The reporter added a new follow-up message.",
            kind="info",
            complaint_code=complaint.complaint_code,
        )

    log_audit(
        db,
        action="COMPLAINT_FOLLOWUP",
        user=current_user,
        target_type="complaint",
        target_id=complaint.complaint_code,
        details="Student posted a follow-up note",
        ip_address=get_client_ip(request),
    )
    db.commit()
    updated = _find_complaint_by_ref(db, complaint.complaint_code)
    return {"complaint": serialize_complaint(updated, current_user, include_details=True)}


@router.get("/{complaint_ref}/evidence/{evidence_id}")
def download_evidence(
    complaint_ref: str,
    evidence_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    complaint = _find_complaint_by_ref(db, complaint_ref)
    verify_complaint_access(current_user, complaint)

    ev = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.id == evidence_id, EvidenceFile.complaint_id == complaint.id)
        .first()
    )
    if not ev:
        raise HTTPException(status_code=404, detail="Evidence file not found.")

    path = (UPLOAD_DIR / ev.stored_filename).resolve()
    if UPLOAD_DIR.resolve() not in path.parents or not path.exists():
        raise HTTPException(status_code=404, detail="Stored evidence file is unavailable.")

    return FileResponse(
        path=str(path),
        media_type=ev.content_type,
        filename=ev.original_filename,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="{ev.original_filename}"',
        },
    )


@router.get("/{complaint_ref}/report", response_class=HTMLResponse)
def download_report(
    complaint_ref: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    complaint = _find_complaint_by_ref(db, complaint_ref)
    verify_complaint_access(current_user, complaint)

    timeline = [t for t in complaint.timeline if (current_user.role == "admin" or not t.is_internal)]
    hide_identity = complaint.is_anonymous and current_user.role == "admin"
    doc = build_complaint_html_report(complaint, timeline, current_user.role, hide_identity)
    return HTMLResponse(
        content=doc,
        headers={
            "Content-Disposition": f'inline; filename="{complaint.complaint_code}-report.html"',
            "Cache-Control": "no-store",
        },
    )
