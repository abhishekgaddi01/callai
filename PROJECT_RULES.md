# CallMate AI — Production Project Rules & Architectural Guidelines

## 1. Core Principles
- **No Mock or Fake Data in Production:** All dashboard metrics, call records, contacts, and audit logs are queried dynamically from the database. Empty states are rendered gracefully with contextual call-to-actions.
- **Server-Side Security & RBAC:** Never trust client-side role claims. All protected endpoints verify JWT authenticity, user identity, active account status, and role permissions (`USER`, `ADMIN`, `SUPERADMIN`).
- **Data Isolation:** All user queries MUST enforce tenant/user ownership (`where(Model.user_id == current_user.id)`). Users cannot read, update, or delete other users' records.
- **Multilingual Support:** Native first-class support for Indian languages (Kannada, Hindi, English).
- **Explicit User Confirmation:** AI-generated messages require review and explicit user confirmation before scheduling or initiating calls.
- **Durable Scheduling:** Prevents duplicate scheduling, handles timezones cleanly (Asia/Kolkata default), and tracks real call states (`SCHEDULED`, `QUEUED`, `INITIATING`, `IN_PROGRESS`, `COMPLETED`, `FAILED`, `CANCELLED`).

## 2. Technology Stack
- **Frontend:** Next.js (App Router), React 19, TypeScript, Tailwind CSS, Lucide React, Framer Motion, Recharts.
- **Backend:** FastAPI, Python 3.12, SQLAlchemy 2.0 (async), Pydantic v2, Alembic, SQLite (local dev) / PostgreSQL (production).
- **Security:** Passwords hashed with bcrypt, JWT access/refresh tokens with HS256/RS256, HMAC webhook verification, CSP and security headers.
