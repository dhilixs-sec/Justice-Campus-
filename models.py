"""SQLAlchemy ORM models for Justice Campus."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuthorityDepartment(Base):
    __tablename__ = "authority_departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    code = Column(String(30), unique=True, nullable=False)
    description = Column(Text, default="", nullable=False)
    handles_categories = Column(String(400), default="", nullable=False)  # comma-separated
    email = Column(String(160), default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    admins = relationship("User", back_populates="department")
    complaints = relationship("Complaint", back_populates="assigned_authority")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(160), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, index=True)  # "student" or "admin"
    admin_scope = Column(String(30), nullable=True)  # "super_admin" or "department_admin"
    department_id = Column(Integer, ForeignKey("authority_departments.id", ondelete="SET NULL"), nullable=True)

    # Student-specific profile fields
    register_number = Column(String(50), unique=True, nullable=True)
    academic_dept = Column(String(120), nullable=True)
    year_of_study = Column(String(20), nullable=True)
    phone = Column(String(30), nullable=True)

    preferred_lang = Column(String(5), default="en", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    department = relationship("AuthorityDepartment", back_populates="admins")
    complaints = relationship("Complaint", back_populates="student", foreign_keys="Complaint.student_id")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class ComplaintCounter(Base):
    """Atomic per-year counter for collision-safe unique Complaint IDs (JC-YYYY-NNNN)."""
    __tablename__ = "complaint_counters"

    year = Column(Integer, primary_key=True)
    last_value = Column(Integer, nullable=False, default=0)


class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    complaint_code = Column(String(30), unique=True, index=True, nullable=False)  # e.g. JC-2026-0001
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    title = Column(String(180), nullable=False)
    category = Column(String(60), nullable=False, index=True)
    suggested_category = Column(String(60), nullable=True)
    description = Column(Text, nullable=False)
    location = Column(String(180), default="", nullable=False)
    incident_date = Column(String(20), nullable=True)  # YYYY-MM-DD

    priority = Column(String(20), default="Medium", nullable=False, index=True)
    status = Column(String(30), default="Submitted", nullable=False, index=True)

    is_anonymous = Column(Boolean, default=False, nullable=False)
    is_escalated = Column(Boolean, default=False, nullable=False)
    escalation_reason = Column(Text, default="", nullable=False)
    escalated_at = Column(DateTime(timezone=True), nullable=True)

    assigned_authority_id = Column(
        Integer, ForeignKey("authority_departments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    resolution_notes = Column(Text, default="", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    status_updated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)

    student = relationship("User", back_populates="complaints", foreign_keys=[student_id])
    assigned_authority = relationship("AuthorityDepartment", back_populates="complaints")
    timeline = relationship(
        "ComplaintTimeline",
        back_populates="complaint",
        order_by="ComplaintTimeline.created_at.asc()",
        cascade="all, delete-orphan",
    )
    evidence_files = relationship(
        "EvidenceFile",
        back_populates="complaint",
        order_by="EvidenceFile.uploaded_at.asc()",
        cascade="all, delete-orphan",
    )


class ComplaintTimeline(Base):
    __tablename__ = "complaint_timeline"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_label = Column(String(120), nullable=False)  # Safe display name (masks anonymous students)
    actor_role = Column(String(30), nullable=False)  # student, admin, system

    status = Column(String(30), nullable=False)
    action_title = Column(String(160), nullable=False)
    note = Column(Text, default="", nullable=False)
    is_internal = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaint = relationship("Complaint", back_populates="timeline")


class EvidenceFile(Base):
    __tablename__ = "evidence_files"

    id = Column(Integer, primary_key=True, index=True)
    complaint_id = Column(Integer, ForeignKey("complaints.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(200), nullable=False)
    stored_filename = Column(String(120), unique=True, nullable=False)
    content_type = Column(String(80), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    complaint = relationship("Complaint", back_populates="evidence_files")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    complaint_code = Column(String(30), nullable=True)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    kind = Column(String(30), default="info", nullable=False)  # info, status, escalation, assignment
    is_read = Column(Boolean, default=False, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="notifications")


class AuditLog(Base):
    """Immutable security and governance audit trail."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_email = Column(String(160), default="system", nullable=False)
    actor_role = Column(String(30), default="system", nullable=False)
    action = Column(String(80), nullable=False, index=True)
    target_type = Column(String(50), default="", nullable=False)
    target_id = Column(String(80), default="", nullable=False)
    details = Column(Text, default="", nullable=False)
    ip_address = Column(String(64), default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class ContactInquiry(Base):
    __tablename__ = "contact_inquiries"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(160), nullable=False)
    subject = Column(String(180), nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("id", name="uq_contact_inquiry_id"),)
