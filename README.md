# CallMate AI — Your Personal AI Call Assistant for India 🇮🇳

> **CallMate AI** enables individuals and professionals across India to prepare spoken messages in **Kannada (ಕನ್ನಡ), Hindi (हिंदी), and English**, select natural AI voice profiles, schedule automated permitted calls, review transcripts, and extract follow-up action items.

---

## 🏛️ System Architecture

CallMate AI is built as a production-grade modular monolith adhering strictly to zero-mock principles, server-side RBAC, and data isolation.

```
AI-callassistant/
├── backend/                   # Independent FastAPI Backend Service (Python 3.12)
│   ├── app/                   # API routes, Core, Models, Schemas, Services, Worker
│   ├── scripts/               # Admin bootstrap and migration runners
│   ├── storage/               # Audio uploads and local media storage
│   ├── tests/                 # Automated Pytest test suites
│   ├── callmate.db            # SQLite development database
│   ├── Dockerfile             # Self-contained backend Docker image
│   ├── requirements.txt       # Python dependencies
│   ├── run.py                 # Backend entrypoint (uvicorn reload)
│   ├── run_backend.ps1        # 1-click independent backend launcher
│   ├── run_tests.ps1          # 1-click independent test runner
│   ├── pytest.ini             # Pytest configuration
│   ├── README.md              # Dedicated backend documentation
│   └── .env.example           # Environment template
│
├── frontend/                  # Independent Next.js 15 Web Application (TypeScript)
│   ├── public/                # Static assets and audio preview files
│   ├── src/                   # Next.js App router, UI components, context, API client
│   ├── Dockerfile             # Self-contained multi-stage frontend Docker image
│   ├── package.json           # Frontend dependencies and scripts
│   ├── run_frontend.ps1       # 1-click independent frontend launcher
│   ├── tailwind.config.ts     # Styling and theme tokens
│   ├── tsconfig.json          # TypeScript configuration
│   ├── README.md              # Dedicated frontend documentation
│   └── .env.local.example     # Frontend environment template
│
├── docker-compose.yml         # Container orchestration (FastAPI, Next.js, Postgres, Redis)
├── package.json               # Root npm workspace shortcuts (dev, build, typecheck, test)
├── run_dev.ps1                # Unified 1-click development runner (starts both)
├── run_tests.ps1              # Unified 1-click test runner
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

### 1. Unified 1-Click Development Runner (Starts Both)
```powershell
# From project root (via npm or PowerShell):
npm run dev
# Or:
.\run_dev.ps1
```
This automatically starts:
- Python FastAPI Backend on **http://127.0.0.1:8000**
- Next.js 15 Frontend on **http://localhost:3000**

---

### 2. Running Backend Independently
```powershell
cd backend
.\run_backend.ps1
```
Or manually:
```powershell
.\backend\.venv\Scripts\Activate.ps1
cd backend
python run.py
```
- **Backend API:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive API Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Health Check:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

---

### 3. Running Frontend Independently
```powershell
cd frontend
.\run_frontend.ps1
```
Or manually:
```powershell
cd frontend
npm run dev
```
- **Web Application:** [http://localhost:3000](http://localhost:3000)

---

## 🔑 Default Credentials

- **1 Main Admin (Primary Super Administrator):**
  - **Email:** `abhishekpatrot30@gmail.com`
  - **Password:** `Abhi@1234`
  - *Full platform access: can create Sub-Admins, edit modules, and update the Permissions Matrix.*

---

## 🧪 Automated Testing

### Unified Test Runner (Pytest)
```powershell
# From project root (via npm or PowerShell):
npm test
# Or:
.\run_tests.ps1

# Or from backend directory:
cd backend
.\run_tests.ps1
```
**Results:** `23 passed` across auth, RBAC, sub-admin management, phone normalization, scheduling, metrics, and multilingual AI.

### Frontend Typecheck & Production Build
```powershell
npm run typecheck
npm run build
```
**Results:** `Compiled successfully • Generating static pages (21/21)` (Zero TypeScript or bundling errors).

---

## 🐳 Docker Deployment

To launch the full production stack with PostgreSQL, Redis, FastAPI, and Next.js:
```bash
docker-compose up --build -d
```
