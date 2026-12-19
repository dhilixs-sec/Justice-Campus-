"""Idempotent database bootstrap & clearly-flagged demonstration dataset for Justice Campus.

Run via:
    python -m backend.seed

Passwords for seeded accounts are read from environment variables:
  DEMO_ADMIN_PASSWORD, DEMO_DEPT_ADMIN_PASSWORD, DEMO_STUDENT_PASSWORD
If not provided, strong random passwords are generated and printed once to stdout.
No credentials are hardcoded in application code or frontend files.
"""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timedelta, timezone

from backend.database import SessionLocal, init_db
from backend.models import (
    AuthorityDepartment,
    Complaint,
    ComplaintCounter,
    ComplaintTimeline,
    Notification,
    User,
)
from backend.security import hash_password

AUTHORITIES = [
    {
        "code": "ANTI_RAGGING",
        "name": "Anti-Ragging & Student Safety Committee",
        "description": "Investigates bullying, ragging, intimidation, and physical/cyber safety concerns.",
        "handles_categories": "Bullying",
        "email": "antiragging@justicecampus.edu",
    },
    {
        "code": "ICC",
        "name": "Internal Complaints Committee (ICC)",
        "description": "Confidential cell handling harassment and unsafe conduct grievances.",
        "handles_categories": "Harassment",
        "email": "icc@justicecampus.edu",
    },
    {
        "code": "EO_CELL",
        "name": "Equal Opportunity & Ethics Cell",
        "description": "Addresses discrimination, bias, and fairness complaints across campus.",
        "handles_categories": "Discrimination",
        "email": "equalopportunity@justicecampus.edu",
    },
    {
        "code": "ACADEMIC",
        "name": "Academic Grievance Redressal Board",
        "description": "Reviews examination, grading, attendance, and curriculum issues.",
        "handles_categories": "Academic Issues",
        "email": "academics.grievance@justicecampus.edu",
    },
    {
        "code": "HOSTEL",
        "name": "Hostel & Mess Welfare Office",
        "description": "Resolves residence hall maintenance, mess hygiene, and warden concerns.",
        "handles_categories": "Hostel Issues",
        "email": "hostel.welfare@justicecampus.edu",
    },
    {
        "code": "FACILITIES",
        "name": "Campus Estates & Infrastructure Desk",
        "description": "Handles classrooms, Wi-Fi, water, sanitation, transport, and lighting.",
        "handles_categories": "Campus Facilities",
        "email": "facilities@justicecampus.edu",
    },
    {
        "code": "GENERAL",
        "name": "Dean of Student Affairs — General Desk",
        "description": "Coordinates cross-department and miscellaneous campus grievances.",
        "handles_categories": "Other Issues",
        "email": "studentaffairs@justicecampus.edu",
    },
]


def _pick_password(env_var: str) -> tuple[str, bool]:
    from_env = os.getenv(env_var, "").strip()
    if from_env:
        return from_env, False
    # Generate a strong alphanumeric password with mixed case and digits
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    return "Jc-" + "".join(secrets.choice(alphabet) for _ in range(12)), True


def seed_database(verbose: bool = True) -> dict:
    init_db()
    db = SessionLocal()
    created_credentials = {}
    try:
        dept_map: dict[str, AuthorityDepartment] = {}
        for spec in AUTHORITIES:
            dept = db.query(AuthorityDepartment).filter_by(code=spec["code"]).first()
            if not dept:
                dept = AuthorityDepartment(**spec)
                db.add(dept)
                db.flush()
            dept_map[spec["code"]] = dept

        # Chief Grievance Officer (Super Admin)
        super_email = "cgo.admin@justicecampus.edu"
        super_admin = db.query(User).filter_by(email=super_email).first()
        if not super_admin:
            pw, generated = _pick_password("DEMO_ADMIN_PASSWORD")
            super_admin = User(
                full_name="Dr. Meenakshi Sundaram",
                email=super_email,
                password_hash=hash_password(pw),
                role="admin",
                admin_scope="super_admin",
                department_id=None,
                is_demo=True,
                is_active=True,
            )
            db.add(super_admin)
            db.flush()
            created_credentials["Chief Grievance Officer (Super Admin)"] = (super_email, pw, generated)

        # Department Admin (Hostel Office) — demonstrates scoped department permissions
        dept_admin_email = "hostel.admin@justicecampus.edu"
        dept_admin = db.query(User).filter_by(email=dept_admin_email).first()
        if not dept_admin:
            pw, generated = _pick_password("DEMO_DEPT_ADMIN_PASSWORD")
            dept_admin = User(
                full_name="Prof. Rajeshwari K",
                email=dept_admin_email,
                password_hash=hash_password(pw),
                role="admin",
                admin_scope="department_admin",
                department_id=dept_map["HOSTEL"].id,
                is_demo=True,
                is_active=True,
            )
            db.add(dept_admin)
            db.flush()
            created_credentials["Hostel Welfare Admin (Dept Scoped)"] = (dept_admin_email, pw, generated)

        # Demo Student 1
        st1_email = "arjun.student@justicecampus.edu"
        st1 = db.query(User).filter_by(email=st1_email).first()
        if not st1:
            pw, generated = _pick_password("DEMO_STUDENT_PASSWORD")
            st1 = User(
                full_name="Arjun Prakash",
                email=st1_email,
                password_hash=hash_password(pw),
                role="student",
                register_number="23CSE104",
                academic_dept="Computer Science & Engineering",
                year_of_study="3rd Year",
                phone="9876543210",
                is_demo=True,
                is_active=True,
            )
            db.add(st1)
            db.flush()
            created_credentials["Demo Student 1"] = (st1_email, pw, generated)

        # Demo Student 2 (used to verify strict student isolation in tests & demos)
        st2_email = "priya.student@justicecampus.edu"
        st2 = db.query(User).filter_by(email=st2_email).first()
        if not st2:
            pw2, generated2 = _pick_password("DEMO_STUDENT2_PASSWORD")
            st2 = User(
                full_name="Priya Dharshini",
                email=st2_email,
                password_hash=hash_password(pw2),
                role="student",
                register_number="24ECE052",
                academic_dept="Electronics & Communication",
                year_of_study="2nd Year",
                phone="9123456780",
                is_demo=True,
                is_active=True,
            )
            db.add(st2)
            db.flush()
            created_credentials["Demo Student 2"] = (st2_email, pw2, generated2)

        # Seed clearly flagged DEMO complaints only if none exist yet
        existing_demo = db.query(Complaint).filter(Complaint.is_demo.is_(True)).count()
        now = datetime.now(timezone.utc)
        year = now.year

        if existing_demo == 0:
            samples = [
                {
                    "code": f"JC-{year}-0001",
                    "student": st1,
                    "title": "[DEMO] Drinking water purifier out of service in Block B",
                    "category": "Campus Facilities",
                    "priority": "High",
                    "status": "In Progress",
                    "location": "Academic Block B — 2nd Floor",
                    "incident_date": (now - timedelta(days=6)).strftime("%Y-%m-%d"),
                    "description": "The RO drinking water dispenser near Lab 204 has not been dispensing clean water for nearly a week. Students have to walk to the ground floor between lab sessions.",
                    "dept": dept_map["FACILITIES"],
                    "is_anonymous": False,
                    "is_escalated": False,
                    "days_ago": 6,
                    "timeline": [
                        (6, "Submitted", "Grievance Submitted", "Arjun Prakash", "student", "Submitted under Campus Facilities."),
                        (5, "Under Review", "Assigned & Verified", "Dr. Meenakshi Sundaram", "admin", "Verified by Block B floor coordinator; forwarded to Estates."),
                        (2, "In Progress", "Replacement Cartridge Ordered", "Estates Desk", "admin", "Vendor scheduled for RO filter replacement within 48 hours."),
                    ],
                },
                {
                    "code": f"JC-{year}-0002",
                    "student": st1,
                    "title": "[DEMO] Repeated night-time mess hygiene concerns in Boys Hostel 2",
                    "category": "Hostel Issues",
                    "priority": "High",
                    "status": "Under Review",
                    "location": "Hostel Block 2 — Dining Hall",
                    "incident_date": (now - timedelta(days=5)).strftime("%Y-%m-%d"),
                    "description": "Several students noticed uncovered utensils and poor kitchen ventilation during dinner hours. Requesting a formal hygiene inspection and corrective schedule.",
                    "dept": dept_map["HOSTEL"],
                    "is_anonymous": False,
                    "is_escalated": True,
                    "escalation_reason": "Remained in 'Under Review' beyond 72-hour SLA threshold.",
                    "days_ago": 5,
                    "timeline": [
                        (5, "Submitted", "Grievance Submitted", "Arjun Prakash", "student", "Logged with Hostel & Mess Welfare Office."),
                        (4, "Under Review", "Inspection Initiated", "Prof. Rajeshwari K", "admin", "Scheduled surprise kitchen audit with student council rep."),
                        (0, "Under Review", "SLA Delay Reminder — Escalated", "SLA Monitor (System)", "system", "Escalated for expedited action after exceeding 72h review window."),
                    ],
                },
                {
                    "code": f"JC-{year}-0003",
                    "student": st1,
                    "title": "[DEMO] Internal assessment marks mismatch in Data Structures",
                    "category": "Academic Issues",
                    "priority": "Medium",
                    "status": "Resolved",
                    "location": "CSE Department Portal",
                    "incident_date": (now - timedelta(days=14)).strftime("%Y-%m-%d"),
                    "description": "My Cycle Test 2 score was entered as 14 instead of 24 on the internal marks portal. I have the signed answer script as verification.",
                    "dept": dept_map["ACADEMIC"],
                    "is_anonymous": False,
                    "is_escalated": False,
                    "resolution_notes": "Answer script verified with course faculty. Marks corrected from 14 to 24 and published on the ERP portal.",
                    "days_ago": 14,
                    "timeline": [
                        (14, "Submitted", "Grievance Submitted", "Arjun Prakash", "student", "Submitted with request for mark sheet verification."),
                        (12, "Under Review", "Forwarded to HoD", "Dr. Meenakshi Sundaram", "admin", "Requested original script ledger from course coordinator."),
                        (10, "In Progress", "Script Verification Completed", "Academic Board", "admin", "Confirmed clerical entry mismatch (+10 marks)."),
                        (9, "Resolved", "Marks Corrected & Published", "Academic Board", "admin", "Portal updated to 24/25. Student notified to confirm."),
                    ],
                },
                {
                    "code": f"JC-{year}-0004",
                    "student": st2,
                    "title": "[DEMO] Confidential report of verbal intimidation near library walkway",
                    "category": "Bullying",
                    "priority": "Critical",
                    "status": "Under Review",
                    "location": "Central Library — East Walkway",
                    "incident_date": (now - timedelta(days=3)).strftime("%Y-%m-%d"),
                    "description": "A group of senior students repeatedly blocked first-year students leaving evening study hours and made threatening remarks. Requesting increased security patrol and discreet inquiry.",
                    "dept": dept_map["ANTI_RAGGING"],
                    "is_anonymous": True,
                    "is_escalated": False,
                    "days_ago": 3,
                    "timeline": [
                        (3, "Submitted", "Grievance Submitted", "Anonymous Student", "student", "Anonymous mode enabled under campus safety policy."),
                        (2, "Under Review", "Assigned to Anti-Ragging Squad", "Dr. Meenakshi Sundaram", "admin", "CCTV review requested for the East Walkway 6:30–8:00 PM."),
                    ],
                },
                {
                    "code": f"JC-{year}-0005",
                    "student": st2,
                    "title": "[DEMO] Campus shuttle evening lighting and bus bay shelter",
                    "category": "Campus Facilities",
                    "priority": "Low",
                    "status": "Closed",
                    "location": "Main Gate — Bus Bay 3",
                    "incident_date": (now - timedelta(days=28)).strftime("%Y-%m-%d"),
                    "description": "The floodlight above Bus Bay 3 flickers off after 6 PM making it difficult for late commuters to see boarding numbers safely.",
                    "dept": dept_map["FACILITIES"],
                    "is_anonymous": False,
                    "is_escalated": False,
                    "resolution_notes": "Replaced LED fixture with higher-lumen weatherproof unit and added reflective bay signage.",
                    "days_ago": 28,
                    "timeline": [
                        (28, "Submitted", "Grievance Submitted", "Priya Dharshini", "student", "Reported evening visibility issue at Bus Bay 3."),
                        (26, "Under Review", "Site Survey Logged", "Dr. Meenakshi Sundaram", "admin", "Electrical maintenance inspected pole circuit."),
                        (22, "In Progress", "LED Fixture Replacement", "Estates Desk", "admin", "Installed new 150W LED floodlight."),
                        (20, "Resolved", "Issue Resolved", "Estates Desk", "admin", "Verified illumination level after 7 PM."),
                        (18, "Closed", "Case Closed", "Dr. Meenakshi Sundaram", "admin", "No further complaints reported; archived."),
                    ],
                },
                {
                    "code": f"JC-{year}-0006",
                    "student": st1,
                    "title": "[DEMO] Unresolved hostel Wi-Fi outage on 3rd floor wing",
                    "category": "Hostel Issues",
                    "priority": "Medium",
                    "status": "Submitted",
                    "location": "Hostel Block 2 — 3rd Floor",
                    "incident_date": (now - timedelta(days=3)).strftime("%Y-%m-%d"),
                    "description": "Access point H2-3F-B drops connectivity every 10 minutes, disrupting online coding assignments and exam preparation.",
                    "dept": dept_map["HOSTEL"],
                    "is_anonymous": False,
                    "is_escalated": False,
                    "days_ago": 3,
                    "timeline": [
                        (3, "Submitted", "Grievance Submitted", "Arjun Prakash", "student", "Submitted under Hostel Issues."),
                    ],
                },
            ]

            for s in samples:
                created_at = now - timedelta(days=s["days_ago"])
                status_updated_at = now - timedelta(days=s["timeline"][-1][0])
                resolved_at = (
                    status_updated_at if s["status"] in {"Resolved", "Closed"} else None
                )
                closed_at = status_updated_at if s["status"] == "Closed" else None

                comp = Complaint(
                    complaint_code=s["code"],
                    student_id=s["student"].id,
                    title=s["title"],
                    category=s["category"],
                    suggested_category=s["category"],
                    description=s["description"],
                    location=s["location"],
                    incident_date=s["incident_date"],
                    priority=s["priority"],
                    status=s["status"],
                    is_anonymous=s["is_anonymous"],
                    is_escalated=s["is_escalated"],
                    escalation_reason=s.get("escalation_reason", ""),
                    escalated_at=now if s["is_escalated"] else None,
                    assigned_authority_id=s["dept"].id,
                    resolution_notes=s.get("resolution_notes", ""),
                    is_demo=True,
                    created_at=created_at,
                    updated_at=status_updated_at,
                    status_updated_at=status_updated_at,
                    resolved_at=resolved_at,
                    closed_at=closed_at,
                )
                db.add(comp)
                db.flush()

                for days_back, st_label, action_title, actor, role, note in s["timeline"]:
                    db.add(
                        ComplaintTimeline(
                            complaint_id=comp.id,
                            actor_user_id=None,
                            actor_label=actor,
                            actor_role=role,
                            status=st_label,
                            action_title=action_title,
                            note=note,
                            is_internal=False,
                            created_at=now - timedelta(days=days_back),
                        )
                    )

            counter = db.query(ComplaintCounter).filter_by(year=year).first()
            if not counter:
                db.add(ComplaintCounter(year=year, last_value=6))
            elif counter.last_value < 6:
                counter.last_value = 6

            db.add(
                Notification(
                    user_id=st1.id,
                    complaint_code=f"JC-{year}-0001",
                    title="[DEMO] Update on Block B water purifier",
                    message="Replacement cartridge has been ordered and installation is scheduled.",
                    kind="status",
                    is_read=False,
                )
            )
            db.add(
                Notification(
                    user_id=super_admin.id,
                    complaint_code=f"JC-{year}-0002",
                    title="[DEMO] SLA Reminder: Escalated Case",
                    message="Hostel hygiene complaint exceeded the 72-hour review SLA.",
                    kind="escalation",
                    is_read=False,
                )
            )

        db.commit()

        if verbose:
            print("Justice Campus database seeded successfully.")
            if created_credentials:
                print("\nGenerated Demo Accounts (save these — shown once on creation):")
                for label, (email, pw, _gen) in created_credentials.items():
                    print(f"  - {label}: {email} | Password: {pw}")
            else:
                print("All demo accounts and authority cells already exist.")
        return created_credentials
    finally:
        db.close()


if __name__ == "__main__":
    seed_database(verbose=True)
