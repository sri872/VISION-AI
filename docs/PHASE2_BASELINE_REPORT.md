# VISION AI — Phase 2: Workspace Setup, Extraction & Baseline Verification Report

**Date:** 2026-11-30  
**Workspace:** `/Users/srishanthbiradar/Desktop/VISION-AI`  
**Host Environment:** macOS (Apple Silicon), Python 3.12.3, Node.js v26.10.0, npm 11.19.1

---

## 1. Workspace

- **Exact Path:** `/Users/srishanthbiradar/Desktop/VISION-AI`
- **Extracted Structure:**
  ```text
  VISION-AI/
  ├── Automated-Content-Transformation-Platform-main/
  │   ├── .env                          # Created from .env.example (local config, no secrets)
  │   ├── .env.example
  │   ├── .gitignore
  │   ├── AGENTS.md, ARCHITECTURE.md, COMPLETION_PLAN.md, DECISIONS.md, HANDOFF.md, README.md, TASKS.md
  │   ├── docker-compose.yml
  │   ├── generate_presentation.py
  │   ├── pytest.ini
  │   ├── backend/
  │   │   ├── app/                      # FastAPI application, DB models, ML engines, pipelines, services
  │   │   ├── tests/                    # 7 pytest modules (74 tests)
  │   │   ├── requirements.txt
  │   │   ├── content_transformer.db    # Auto-initialized SQLite fallback database
  │   │   └── venv/                     # Dedicated Python 3.12.3 virtual environment
  │   ├── docs/                         # Original ACTP documentation
  │   ├── frontend/
  │   │   ├── src/                      # Next.js 14 App Router pages & components
  │   │   ├── tests/                    # Jest component tests & Playwright E2E
  │   │   ├── node_modules/             # Installed via npm ci
  │   │   ├── package.json
  │   │   └── package-lock.json
  │   └── sample_data/
  └── docs/
      └── PHASE2_BASELINE_REPORT.md     # This report
  ```
- **Original Files Preserved:**
  - `/Users/srishanthbiradar/Downloads/Automated-Content-Transformation-Platform-main.zip` (`520K`) — untouched.
  - `/Users/srishanthbiradar/Downloads/CV 471.zip` (`26M`) — untouched and not extracted into application source directories.
  - All original ACTP README, docs, source code, tests, configuration, and lockfiles preserved without reorganization.

---

## 2. Environment

### Backend
- **Python:** `3.12.3` (`/usr/local/bin/python3`)
- **Virtual Environment:** `/Users/srishanthbiradar/Desktop/VISION-AI/Automated-Content-Transformation-Platform-main/backend/venv`
- **Dependencies:** Installed from `backend/requirements.txt` with zero version overrides or conflicts:
  - `fastapi==0.165.0`, `uvicorn==0.55.0`, `pydantic==2.14.4`, `pydantic-settings==2.16.3`
  - `sqlalchemy==2.1.9`, `alembic==1.20.1`, `psycopg==3.3.9`, `aiosqlite==0.22.1`
  - `torch==2.15.0` (`mps: False`, CPU mode), `transformers==5.24.1`, `groq==1.7.0`, `scikit-learn==1.9.1`
  - `pymupdf==2.2`, `python-docx==1.2.0`, `beautifulsoup4==4.15.0`, `trafilatura==2.4.0`
  - `rouge-score==0.1.2`, `nltk==3.10.4`, `reportlab==5.1.2`
  - `pytest==9.2.0`, `pytest-asyncio==1.5.0`, `httpx==0.29.0`
- **Import Verification:** All main backend imports succeeded (`fastapi`, `uvicorn`, `pydantic`, `sqlalchemy`, `fitz`, `docx`, `bs4`, `trafilatura`, `torch`, `transformers`, `groq`, `sklearn`, `scipy`, `numpy`, `rouge_score`, `nltk`, `reportlab`, `pytest`, `httpx`).

### Frontend
- **Node.js:** `v26.10.0`
- **npm:** `11.19.1`
- **Dependencies:** Installed cleanly via `npm ci` using existing `package-lock.json` (`499` packages added; `next@14.2.35`, `react@18.3.1`, `recharts@2.15.4`, `jest@30.5.2`, `@playwright/test@1.65.1`).

### Configuration
- Created `Automated-Content-Transformation-Platform-main/.env` from `.env.example`:
  - `GROQ_API_KEY=` left empty (Groq is optional; `is_available()` cleanly returns `False`).
  - `HF_TOKEN=` left empty.
  - Primary `DATABASE_URL` points to PostgreSQL; SQLite fallback (`sqlite:///./content_transformer.db`) is preserved and active.

---

## 3. Backend Baseline

- **Startup Status:** **PASS** — FastAPI started on `http://127.0.0.1:8000` via `uvicorn app.main:app`.
- **Database Status:** **PASS** — PostgreSQL unavailable locally; automatic fallback to SQLite succeeded (`database_engine: "sqlite"`, tables initialized on startup).
- **API Health & Endpoints Verified:**
  - `GET /` → `200 OK`
  - `GET /api/health` → `200 OK` (`{"status":"ok","database":"connected","database_engine":"sqlite","gpu":{"available":false,...}}`)
  - `GET /docs` → `200 OK` (Swagger UI loads)
  - `GET /api/models` → `200 OK` (5 models registered: `extractive/textrank`, `extractive/tfidf`, `groq/openai/gpt-oss-120b`, `seq2seq/google_flan-t5-base`, `seq2seq/facebook_bart-base`)
  - `GET /api/documents` → `200 OK` (`[]`)
  - `GET /api/datasets` → `200 OK` (`SIH-ACTP-Benchmark-v1` present)
  - `GET /api/evaluations/compare-all` → `200 OK` (`[]`)
- **Pytest Suite (`./backend/venv/bin/pytest backend/tests/ -v`):**
  - **Total:** `74`
  - **Passed:** `56`
  - **Failed:** `18`
  - **Errors:** `0`
  - **Skipped:** `0`
  - **Warnings:** `3` (`StarletteDeprecationWarning: HTTP_422_UNPROCESSABLE_ENTITY`)
  - **Runtime:** `8.38s`

---

## 4. Frontend Baseline

- **Startup Status:** **PASS (Dev Server Starts)** — Next.js `14.2.35` dev server started on `http://localhost:3000` (`Ready in 1304ms`).
- **TypeScript (`npx tsc --noEmit --incremental false`):** **FAIL** (`4` errors in `4` files: `Cannot find module '@/lib/utils'`).
- **Lint (`npm run lint`):** **FAIL / BLOCKED** — `next lint` prompts interactively for ESLint configuration because `.eslintrc.json` is not present.
- **Component Tests (`npx jest`):** **PARTIAL FAIL** — `1` suite passed (`TransformPage.test.tsx`, `6/6` tests passed), `1` suite failed (`Sidebar.test.tsx`, cannot resolve `@/lib/utils`). Warning: `Unknown option "setupFilesAfterSetup"` in `jest.config.js`.
- **Production Build (`npm run build`):** **FAIL** — Webpack compilation failed with `Module not found: Can't resolve '@/lib/utils'` in 4 files.
- **Page Verification (`http://localhost:3000`):** **FAIL** — All 7 routes (`/`, `/documents`, `/transform`, `/review`, `/models`, `/evaluation`, `/datasets`) returned `HTTP 500` (`Module not found: Can't resolve '@/lib/utils'` via `sidebar.tsx`).

---

## 5. Problems Identified

| # | Problem | Root Cause | Classification | Severity | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **Frontend build, TypeScript, Sidebar test, and all 7 UI routes fail** (`Can't resolve '@/lib/utils'`) | `.gitignore` line 20 contains `lib/`, which caused `frontend/src/lib/` (including `utils.ts` exporting `cn` and `formatBytes`) to be excluded when the source repository was archived. | Missing source file / `.gitignore` issue | **High (Blocker)** | Restore `frontend/src/lib/utils.ts` (`cn`, `formatBytes`) and scope `.gitignore` `lib/` to Python only (e.g. `backend/lib/`). |
| 2 | **16 backend tests fail with `sqlite3.OperationalError: no such table`** (`test_api_ssrf.py`, `test_exports_versioning.py`, `test_foundation.py`, `test_ingestion.py`) | Tests instantiate `TestClient(app)` without a `with` context manager (skipping FastAPI `lifespan` `init_db()`) or call `get_session_factory()` directly without calling `init_db()` on a fresh SQLite DB. | Test issue | **Medium** | Add a `pytest` fixture (e.g., `conftest.py`) that calls `init_db()` before DB/API tests run. |
| 3 | **2 backend tests fail in `test_models.py`** (`test_extractive_textrank_executive_summary`, `test_extractive_faq_format`) | `ExtractiveEngine` was intentionally updated on `2026-11-15` (per `HANDOFF.md`) to use verbatim labels (`Extractive Executive Summary`, `FAQ Source Notes`), leaving old string assertions in `test_models.py`. | Test issue (stale assertions) | **Low** | Update `test_models.py` assertions to match the updated `ExtractiveEngine` output headings. |
| 4 | **`npm run lint` hangs on interactive prompt** | No `.eslintrc.json` config file in `frontend/`. | Existing config issue | **Low** | Add a standard `next/core-web-vitals` `.eslintrc.json` in `frontend/`. |
| 5 | **Jest config warning (`setupFilesAfterSetup`)** | Typo in `frontend/jest.config.js` (`setupFilesAfterSetup` instead of `setupFilesAfterEnv`). | Existing config issue | **Low** | Rename `setupFilesAfterSetup` to `setupFilesAfterEnv` in `frontend/jest.config.js`. |

---

## 6. Baseline Status

**Overall Classification: `FAIL`** (Backend runtime: **PASS WITH LIMITATIONS**; Frontend build & runtime: **FAIL**).

- The **backend** environment, SQLite fallback, FastAPI startup, Swagger docs, and all tested API endpoints are operational (`56/74` tests pass; `18` failures are isolated to test DB initialization and 2 stale test assertions).
- The **frontend** cannot compile or serve any of its 7 pages because `frontend/src/lib/utils.ts` is missing from the source archive due to the `lib/` rule in `.gitignore`.
