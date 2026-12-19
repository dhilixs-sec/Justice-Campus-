"""Public (non-confidential) API endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.config import (
    ALLOW_ANONYMOUS_REPORTING,
    ANONYMOUS_ALLOWED_CATEGORIES,
    COMPLAINT_CATEGORIES,
    COMPLAINT_PRIORITIES,
    COMPLAINT_STATUSES,
)
from backend.database import get_db
from backend.models import AuthorityDepartment, Complaint, ContactInquiry
from backend.schemas import ContactRequest, SuggestCategoryRequest
from backend.security import check_rate_limit, get_client_ip
from backend.services.classifier import suggest_category_and_priority

router = APIRouter(prefix="/api/public", tags=["public"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "Justice Campus API"}


@router.get("/meta")
def public_meta(db: Session = Depends(get_db)):
    """Return safe public metadata & anonymized aggregate counts ONLY."""
    total = db.query(func.count(Complaint.id)).scalar() or 0
    demo_count = db.query(func.count(Complaint.id)).filter(Complaint.is_demo.is_(True)).scalar() or 0
    resolved = (
        db.query(func.count(Complaint.id))
        .filter(Complaint.status.in_(["Resolved", "Closed"]))
        .scalar()
        or 0
    )
    authorities_count = db.query(func.count(AuthorityDepartment.id)).scalar() or 0
    resolution_rate = round((resolved / total) * 100) if total else 0

    return {
        "project_name": "Justice Campus",
        "tagline": "Your Voice, Our Responsibility.",
        "team_name": "Justice Minds",
        "categories": COMPLAINT_CATEGORIES,
        "statuses": COMPLAINT_STATUSES,
        "priorities": COMPLAINT_PRIORITIES,
        "policy": {
            "allow_anonymous_reporting": ALLOW_ANONYMOUS_REPORTING,
            "anonymous_allowed_categories": sorted(ANONYMOUS_ALLOWED_CATEGORIES),
        },
        "aggregates": {
            "total_cases": total,
            "resolved_cases": resolved,
            "resolution_rate_pct": resolution_rate,
            "authority_cells": authorities_count,
            "includes_demo_data": demo_count > 0,
            "demo_cases": demo_count,
        },
    }


@router.post("/suggest-category")
def suggest_category(payload: SuggestCategoryRequest):
    """Local bilingual (EN/TA) AI-assisted category & priority suggestion."""
    return suggest_category_and_priority(payload.title, payload.description)


@router.post("/contact")
def submit_contact(payload: ContactRequest, request: Request, db: Session = Depends(get_db)):
    check_rate_limit(f"contact:{get_client_ip(request)}", max_attempts=6, window_seconds=300)
    inquiry = ContactInquiry(
        name=payload.name.strip(),
        email=payload.email,
        subject=payload.subject.strip(),
        message=payload.message.strip(),
    )
    db.add(inquiry)
    db.commit()
    return {"message": "Your message has been received by the Justice Campus help desk."}
