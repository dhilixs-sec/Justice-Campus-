# JUSTICE CAMPUS — Safe & Transparent Student Grievance Portal

**Tagline:** *Your Voice, Our Responsibility.*  
**Team:** **Justice Minds** — Oviya K, Dhilipkumar N B, Anbu S, Vaishnavi D

Justice Campus is a full-stack, role-protected digital student grievance redressal platform with real database persistence, backend authentication, strict authorization isolation, bilingual (English & Tamil) support, AI-assisted categorization, real-time WebSocket notifications, SLA escalation reminders, analytics, and downloadable reports.

---

## Color System

Refined editorial authority palette honoring the requested colors:
- **Charcoal:** `#1F2124` / `#15171A` (navigation, sidebar, authority hero, primary surfaces)
- **Half White:** `#F7F5F0` / `#FCFBF8` (canvas, cards, clean reading space)
- **Warm Taupe:** `#8C7E72` / `#DFD7CE` / `#6B6056` (borders, metadata, muted labels)
- **Muted Gold:** `#B8975A` / `#C9AC74` / `#9A7B43` (crest, active states, accents, highlights)

---

## Tech Stack

*(Note: Node.js/MySQL are not installed on this workstation, so the application runs on the pre-installed Python full-stack ecosystem with zero external CDN dependencies.)*

- **Backend:** FastAPI + Uvicorn + SQLAlchemy 2.0 + Pydantic v2 + WebSockets
- **Database:** SQLite (WAL mode & foreign keys enforced; PostgreSQL-ready via `DATABASE_URL`)
- **Security:** Argon2id password hashing (`argon2-cffi`), HttpOnly SameSite=Lax JWT cookies (`PyJWT`), CSRF `X-Requested-With` guard, rate limiting, magic-byte upload validation, XSS-escaped rendering, CSP & security headers
- **Frontend:** Responsive SPA built with modular ES6 JavaScript, CSS3 custom properties, custom inline SVG icons & charts (zero CDN dependency, works 100% offline)

---

## Project Structure

```
justice/
├── backend/
│   ├── main.py              # FastAPI app, security headers, CSRF guard, static serving
│   ├── config.py            # Environment config, policy flags, SLA thresholds, secret management
│   ├── database.py          # SQLAlchemy engine, WAL mode, FK enforcement
│   ├── models.py            # Users, Authorities, Complaints, Timeline, Evidence, Notifications, AuditLogs
│   ├── schemas.py           # Strict Pydantic validation schemas
│   ├── security.py          # Argon2id, JWT cookie auth, RBAC, upload validator, audit logger
│   ├── seed.py              # Idempotent bootstrap + clearly flagged DEMO records
│   ├── routers/             # public.py, auth.py, complaints.py, admin.py, notifications.py
│   └── services/            # classifier.py (EN/TA AI), notifications.py (WS), escalation.py, reports.py
├── frontend/
│   ├── index.html
│   ├── css/                 # tokens.css, base.css, landing.css, dashboard.css
│   └── js/                  # app.js, api.js, i18n.js, icons.js, ui.js, charts.js, pages/*
├── tests/
│   └── test_security_and_api.py
├── .env.example
├── requirements.txt
└── README.md
```

---

## Quick Start

1. **Install dependencies** (already present in Python 3.14 on this machine):
   ```powershell
   pip install -r requirements.txt
   ```
2. **Initialize database & demo dataset** (generates random secure demo passwords printed once — no hardcoded passwords in code):
   ```powershell
   python -m backend.seed
   ```
3. **Run the server**:
   ```powershell
   uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
4. **Open in browser**: `http://127.0.0.1:8000`
   - Public Landing Page: `/`
   - Student Login / Register: `/student/login` · `/student/register`
   - Admin Login: `/admin/login`
   - Protected Dashboards: `/student` · `/admin` (always re-verified against `GET /api/auth/me`)

---

## Access Control & Security Model

- **Zero hardcoded credentials** and **zero frontend-only auth** — all sessions are verified server-side using `HttpOnly` JWT cookies.
- **No self-registration for admins** — public `/api/auth/register` always enforces `role="student"`.
- **Strict student isolation (IDOR prevention)** — students can only view, track, comment on, download evidence for, and export reports for their own complaints.
- **Scoped admin permissions** — `department_admin` accounts only access complaints assigned to their cell; `super_admin` (Chief Grievance Officer) oversees all cells, reassignments, escalations, and immutable audit logs.
- **Policy-controlled anonymous reporting** — identity stays masked from reviewers unless legally unmasked by `super_admin` with a mandatory documented justification recorded permanently in `AuditLog`.
- **Secure evidence uploads** — `.png`, `.jpg`, `.jpeg`, `.pdf`, `.txt` only (max 5 MB, max 3 files), magic-byte verified, stored outside web root in `data/uploads/`, served only via RBAC-checked download route.
- **Demo records clearly flagged** — every seeded record carries `is_demo=True` and renders a `DEMO` pill badge, separated cleanly from real student submissions.

---

## Run Automated Security & Functional Tests

```powershell
python -m tests.test_security_and_api
```

Verifies unauthenticated 401 enforcement, privilege-escalation prevention, CSRF protection, role-portal separation, IDOR isolation, department scoping, anonymous masking + audited unmasking, magic-byte upload validation, bilingual EN/TA AI classification, full 5-stage lifecycle, SLA escalation, report generation, and CSV export.
