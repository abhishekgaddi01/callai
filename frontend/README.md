# CallMate AI — Frontend Web Application

High-performance, modern web application built with Next.js 15 (App Router), TypeScript, and Tailwind CSS.

---

## 📁 Directory Architecture

```
frontend/
├── public/                 # Static brand assets, favicons, audio preview samples
├── src/
│   ├── app/                # Next.js App Router pages (Dashboard, Admin, Calls, Contacts, etc.)
│   ├── components/         # Reusable UI components (Sidebar, Modals, StatCards, Navbar)
│   └── lib/                # API client, AuthContext, permissions matrix, utilities
├── Dockerfile              # Self-contained multi-stage frontend Docker image
├── next.config.ts          # Next.js configuration
├── package.json            # Node.js dependencies and build scripts
├── run_frontend.ps1        # 1-click independent frontend launcher
├── tailwind.config.ts      # Tailwind styling configuration
├── tsconfig.json           # TypeScript configuration
└── .env.local.example      # Frontend environment template
```

---

## 🚀 Running the Frontend Independently

### 1. Using PowerShell Script (Recommended)
```powershell
# From the frontend directory
.\run_frontend.ps1
```

### 2. Manual Execution
```powershell
# Install dependencies (first time only)
npm install

# Start development server
npm run dev
```

- **Frontend Application URL:** [http://localhost:3000](http://localhost:3000)

---

## 🔨 Building for Production

```powershell
npm run build
npm start
```

---

## 🔑 Environment Configuration

Create or update `.env.local`:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```
