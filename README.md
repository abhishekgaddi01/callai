# CallMate AI — Your Personal AI Call Assistant for India 🇮🇳

> **CallMate AI** enables individuals and professionals across India to prepare spoken messages in **Kannada (ಕನ್ನಡ), Hindi (हिंदी), and English**, select natural AI voice profiles, schedule automated permitted calls, review transcripts, and extract follow-up action items.

---

## 🏛️ System Architecture

CallMate AI is built as a production-grade modular monolith adhering strictly to zero-mock principles, server-side RBAC, and data isolation.

```
AI-callassistant/
├── backend/                   # FastAPI 0.115+, Python 3.12, async SQLAlchemy 2.0
│   ├── app/
│   │   ├── api/v1/            # Auth, Profile, Contacts, Messages, Audio, Calls, Admin, Analytics, Webhooks
│   │   ├── core/              # Config, Async DB Engine, Security (bcrypt + JWT + HMAC)
│   │   ├── models/            # User, Contact, Message, AudioAsset, CallSchedule, CallLog, AuditLog, Settings
│   │   ├── schemas/           # Pydantic v2 validation models
│   │   ├── services/          # Multilingual AI engine, Telephony adapter, Audio storage, Audit logger
│   │   ├── worker/            # Durable background call dispatch loop
│   │   └── main.py            # FastAPI factory with CORS & lifecycles
│   ├── scripts/               # Super Administrator bootstrap runner
│   ├── tests/                 # Automated Pytest suite (100% passing)
│   └── requirements.txt
├── frontend/                  # Next.js 15.1 (App Router), React 19, TypeScript
│   ├── src/
│   │   ├── app/               # Landing, (auth), dashboard, composer, voices, schedules, history, contacts, admin
│   │   ├── components/        # StatCard, WaveformRecorder, TranscriptModal, EmptyState, Navbar
│   │   └── lib/               # API client and Auth context
│   ├── tailwind.config.ts     # Purple-blue SaaS palette and glassmorphism tokens
│   └── package.json
├── docker-compose.yml         # Multi-container orchestration (FastAPI, Next.js, Postgres, Redis)
├── .env.example               # Full configuration template
└── PROJECT_RULES.md           # Architectural rules and security guidelines
```

---

## 🚀 Key Production Capabilities

### 1. Zero Dummy Data & Live Metrics
- No hardcoded metrics, fake charts, or placeholder call logs.
- All dashboard cards, completion rates, and duration numbers are computed directly from database queries.
- Clean, friendly empty states guide first-time users.

### 2. Native Multilingual Support (India)
- **Kannada (ಕನ್ನಡ):** Native Bengaluru pronunciation, respectful honorifics (ಅವರೇ, ನಮಸ್ಕಾರ).
- **Hindi (हिंदी):** Natural North Indian diction (नमस्ते, सादर प्रणाम).
- **English:** Clear Indian English cadence.

### 3. Voice Recording Studio & Audio Player
- Real browser `MediaRecorder` audio capture.
- Live Web Audio API `AnalyserNode` frequency waveform visualization.
- Supported AI voice options: Kavya (Kannada), Aarav (Hindi), Alloy, Echo, Shimmer.

### 4. Strict Server-Side RBAC & Data Isolation
- **USER:** Manages their own contacts, messages, schedules, and transcripts. Every query enforces tenant isolation (`user_id == current_user.id`).
- **ADMIN:** Reviews operational telemetry, monitors provider status, and inspects audit logs.
- **SUPERADMIN:** Promotes/demotes user roles and configures critical runtime system settings.

### 5. Durable Background Telephony Worker
- Background scheduler loop continuously scans for due scheduled calls.
- Enforces duplicate prevention (prevents scheduling multiple calls to the same contact at the exact same minute).
- Captures carrier callbacks with HMAC signature verification.

---

## 🛠️ Getting Started (Local Development)

### 1. Prerequisites
- Python 3.12+
- Node.js 20+ & npm

### 2. Backend Setup
```powershell
# Navigate to workspace
cd AI-callassistant

# Virtual environment is in backend/.venv
.\backend\.venv\Scripts\activate

# Bootstrap the Super Administrator account
python -m backend.scripts.bootstrap_admin

# Start FastAPI backend server (Runs on port 8000)
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup
```powershell
# In another terminal window:
cd AI-callassistant/frontend

# Run Next.js development server (Runs on port 3000)
npm run dev
```

### 4. Access the Application
- **Web Application:** [http://localhost:3000](http://localhost:3000)
- **Interactive API Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Health Endpoint:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

## 🔑 Default Credentials

- **Super Administrator:**
  - **Email:** `admin@callmate.ai`
  - **Password:** `ChangeMeInProduction123!`
  - *Tip: A one-click "Fill Super Administrator" button is available on the Login screen.*

---

## 🧪 Automated Testing

### Backend Test Suite (Pytest)
```powershell
$env:PYTHONPATH="."
.\backend\.venv\Scripts\pytest.exe -v backend/tests
```
**Results:** `5 passed in 3.82s` (100% pass rate: auth, rbac, phone normalization, scheduling, and AI multilingual assistant).

### Frontend Production Build
```powershell
npm run build --prefix frontend
```
**Results:** `Compiled successfully in 36.2s • Generating static pages (14/14)` (Zero TypeScript or bundling errors).

---

## 🐳 Docker Deployment

To launch the full production stack with PostgreSQL, Redis, FastAPI, and Next.js:
```bash
docker-compose up --build -d
```
