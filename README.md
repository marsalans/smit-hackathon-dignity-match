# DignityMatch Karachi

Calm, zero-graphic-imagery missing and unidentified person matching registry connecting Karachi welfare, hospital, forensic, and civil liaison desks:

- **CPLC Coordination Desk** (Helpline 1102)
- **Edhi Foundation Sohrab Goth**
- **Chhipa Welfare HQ**
- **JPMC Trauma ER**
- **Civil Hospital Karachi ER**
- **NADRA Verification Liaison**
- **Sindh Forensic DNA & Serology Lab (SFDL)**

## Key Features

- **Zero Graphic Imagery Policy**: All public views (`/`, `/case/{case_id}`) render a parametric neutral clinical SVG silhouette driven by structured JSON (`gender`, `build`, `hair_style`, `facial_hair`, `eyewear`, garment colors/patterns, and clickable amber pins for `body_markers`).
- **3-Tier AI Extraction Engine (`app/ai_engine.py`)**:
  1. Primary: `google-genai` SDK (`gemini-helium`, fallback `gemini-3.8-flash`) with strict Pydantic `response_schema`, automatic `AQ.` key handling (`vertexai=True` fallback cached).
  2. Failover Tier 1: Groq OpenAI-compatible API (`openai/gpt-oss-20b`, JSON mode).
  3. Failover Tier 2: Deterministic Python Urdu / Roman Urdu / English parser.
- **Hybrid Matching (`app/matcher.py`)**: Deterministic gender/age/Karachi-zone compatibility + bidirectional multilingual synonym scoring. Never declares a "Confirmed Match".
- **Institutional RBAC & Zero-Leak Vault**: JWT `HttpOnly` cookie sessions, `bcrypt` hashing, `PENDING_APPROVAL` enrollment workflow, private GCS bucket (`dignitymatch-vault-2gjeqo`) with zero public URLs, and automatic local fallbacks when GCP ADC is absent.
- **Safe Share Poster**: Printable bilingual (English + Urdu) card with SVG silhouette, Case ID, facility desk, and QR code pointing to the dossier URL.

## Quick Start (Local)

```bash
python -m venv .venv
source .venv/bin/activate   # or .venv\Scripts\Activate.ps1 on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8080
```

Configure `.env` (never commit `.env`):
```env
GCP_PROJECT=your-gcp-project
GCS_BUCKET=dignitymatch-vault-2gjeqo
JWT_SECRET=change-me
GEMINI_API_KEY=your-key
GROQ_API_KEY=your-key
```

## Demo Staff Accounts

| Role | Email | Password |
| --- | --- | --- |
| `SUPER_ADMIN` | `admin@cplc.khi.demo` | `DemoCplc#2026` |
| `INTAKE_DESK` | `intake@edhi.khi.demo` | `DemoEdhi#2026` |
| `HOSPITAL_ER` | `er@jpmc.khi.demo` | `DemoJpmc#2026` |
| `FORENSIC_LAB` | `dna@sfdl.khi.demo` | `DemoSfdl#2026` |

## Routes

- `/` — Public Family Search Portal (voice search `ur-PK`/`en-PK`, WhatsApp forward paste)
- `/case/{case_id}` — Non-Graphic Case Dossier + Safe Share Poster + Official Verification Form
- `/login` — Staff Portal Login (with 1-click Judge Demo buttons)
- `/enroll` — Partner Organization & Operator Enrollment (`PENDING_APPROVAL`)
- `/desk/intake` — Staff Intake Desk (multilingual notes, safe garment photo, encrypted private vault)
- `/desk/queue` — Verification Tickets, Biometric/DNA Updater, Org Approvals, Zero-Leak Audit Log

## Cloud Run Deployment

```bash
gcloud run deploy dignitymatch-karachi \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated
```
