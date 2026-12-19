"""Authentication, registration, session verification, and profile endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import User
from backend.schemas import (
    LoginRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    StudentRegisterRequest,
)
from backend.security import (
    check_rate_limit,
    clear_session_cookie,
    create_access_token,
    get_client_ip,
    get_current_user,
    hash_password,
    log_audit,
    set_session_cookie,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


def serialize_user(user: User) -> dict:
    data = {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role": user.role,
        "preferred_lang": user.preferred_lang,
        "is_demo": user.is_demo,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }
    if user.role == "student":
        data.update({
            "register_number": user.register_number,
            "academic_dept": user.academic_dept,
            "year_of_study": user.year_of_study,
            "phone": user.phone or "",
        })
    elif user.role == "admin":
        data.update({
            "admin_scope": user.admin_scope,
            "department_id": user.department_id,
            "department_name": user.department.name if user.department else "All Departments",
            "department_code": user.department.code if user.department else "ALL",
        })
    return data


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_student(
    payload: StudentRegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Public student registration ONLY. Admin accounts can never be self-registered."""
    ip = get_client_ip(request)
    check_rate_limit(f"register:{ip}", max_attempts=10, window_seconds=300)

    reg_no = payload.register_number.strip().upper()
    existing = (
        db.query(User)
        .filter(or_(User.email == payload.email, User.register_number == reg_no))
        .first()
    )
    if existing:
        if existing.email == payload.email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this register number already exists.",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email,
        password_hash=hash_password(payload.password),
        role="student",  # Strictly enforced server-side
        admin_scope=None,
        register_number=reg_no,
        academic_dept=payload.academic_dept.strip(),
        year_of_study=payload.year_of_study.strip(),
        phone=(payload.phone or "").strip(),
        preferred_lang="en",
        is_demo=False,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    log_audit(
        db,
        action="STUDENT_REGISTERED",
        user=user,
        target_type="user",
        target_id=str(user.id),
        details=f"Registered student account ({reg_no})",
        ip_address=ip,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    set_session_cookie(response, token)
    return {"user": serialize_user(user), "message": "Account created successfully."}


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    check_rate_limit(f"login:{ip}:{payload.email}", max_attempts=12, window_seconds=60)

    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        log_audit(
            db,
            action="LOGIN_FAILED",
            user=None,
            target_type="auth",
            target_id=payload.email,
            details="Invalid credentials or inactive account",
            ip_address=ip,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if payload.expected_role and payload.expected_role in {"student", "admin"}:
        if user.role != payload.expected_role:
            log_audit(
                db,
                action="LOGIN_ROLE_MISMATCH",
                user=user,
                target_type="auth",
                target_id=str(user.id),
                details=f"Attempted login via '{payload.expected_role}' portal as '{user.role}'",
                ip_address=ip,
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This portal is restricted to {payload.expected_role} accounts. Please use the correct login page.",
            )

    user.last_login_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="LOGIN_SUCCESS",
        user=user,
        target_type="user",
        target_id=str(user.id),
        details=f"Signed in ({user.role}{':' + user.admin_scope if user.admin_scope else ''})",
        ip_address=ip,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    set_session_cookie(response, token)
    return {"user": serialize_user(user), "message": "Signed in successfully."}


@router.post("/logout")
def logout(response: Response, request: Request, db: Session = Depends(get_db)):
    clear_session_cookie(response)
    return {"message": "Signed out successfully."}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {"user": serialize_user(current_user)}


@router.patch("/profile")
def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.preferred_lang is not None:
        current_user.preferred_lang = payload.preferred_lang
    if current_user.role == "student":
        if payload.academic_dept is not None:
            current_user.academic_dept = payload.academic_dept.strip()
        if payload.year_of_study is not None:
            current_user.year_of_study = payload.year_of_study.strip()
        if payload.phone is not None:
            current_user.phone = payload.phone.strip()

    log_audit(
        db,
        action="PROFILE_UPDATED",
        user=current_user,
        target_type="user",
        target_id=str(current_user.id),
        details="Updated profile settings",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(current_user)
    return {"user": serialize_user(current_user), "message": "Profile updated."}


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    current_user.password_hash = hash_password(payload.new_password)
    log_audit(
        db,
        action="PASSWORD_CHANGED",
        user=current_user,
        target_type="user",
        target_id=str(current_user.id),
        details="Password changed by account owner",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Password updated successfully."}
