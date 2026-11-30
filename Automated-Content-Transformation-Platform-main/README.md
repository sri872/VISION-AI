# VISION AI — Unified Multimodal Content Transformation, Computer Vision & Hybrid RAG Platform

**One unified AI workspace combining Document Intelligence, NLP Transformation, Computer Vision (Helmet & Number Plate Analysis), EasyOCR, and Grounded Hybrid RAG.**

---

## Overview

VISION AI integrates:
1. **Automated Content Transformation Platform (ACTP)**: Document ingestion (PDF, DOCX, TXT, URL), traceable chunking, multi-paradigm NLP transformation (Extractive TextRank/TF-IDF, local FLAN-T5/BART, Groq Cloud LLM), atomic claim factual verification, 5-dimensional evaluation, versioning, and PDF/DOCX/MD/TXT export.
2. **Computer Vision & OCR Subsystem (`/vision`)**: 3-stage chained YOLO11 pipeline (`yolo11n.pt` + `helmet-11s.pt` + `license-plate-finetune-v1n.pt`) for `motorcycle`, `rider`, `helmet`, `no_helmet`, and `number_plate` detection, EasyOCR plate text extraction, uncertainty-aware spatial violation assessment, OpenCV sampled video analysis, and UUID-scoped evidence storage.
3. **Hybrid RAG & Multimodal Knowledge Assistant (`/rag`)**: Combines TF-IDF lexical retrieval (`0.4`) and local `sentence-transformers/all-MiniLM-L6-v2` dense semantic embeddings (`0.6`) with automatic lexical fallback, indexing both uploaded documents and Vision/OCR evidence with grounded citations, contradiction detection, and factual verification.

---

## Technology Stack

- **Backend:** FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.x (PostgreSQL 16 + automatic SQLite fallback)
- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, Recharts, Lucide Icons
- **Computer Vision & OCR:** Ultralytics YOLO11, OpenCV (`opencv-python-headless`), Pillow, EasyOCR (`gpu=False` on CPU)
- **NLP & Hybrid RAG:** PyTorch, Hugging Face `transformers`, `scikit-learn` TF-IDF, `all-MiniLM-L6-v2`, `groq`, `pymupdf`, `python-docx`, `rouge-score`, `reportlab`
- **Testing:** `pytest`, `httpx`, Jest, React Testing Library

---

## Project Structure

```text
VISION-AI/
├── docs/                                        # Phase 1–5 audit & acceptance reports
└── Automated-Content-Transformation-Platform-main/
    ├── .env                                     # Local environment config (excluded from Git)
    ├── .env.example                             # Environment template
    ├── backend/
    │   ├── app/
    │   │   ├── api/routes/                      # FastAPI routers (incl. vision.py, rag.py)
    │   │   ├── core/                            # Config, security, logging, exceptions
    │   │   ├── db/models/                       # SQLAlchemy ORM models (incl. vision.py, rag.py)
    │   │   ├── ml/                              # Extractive, Seq2Seq, Groq model registry
    │   │   ├── schemas/                         # Pydantic v2 schemas
    │   │   └── services/
    │   │       ├── vision/                      # Detector, OCR, preprocessing, video, evidence, violation analyzer
    │   │       └── rag/                         # Embeddings, hybrid retriever, indexer, QA service
    │   ├── models_cache/vision/                 # yolo11n.pt, helmet-11s.pt, license-plate-finetune-v1n.pt
    │   ├── tests/                               # 97 pytest unit & integration tests
    │   └── requirements.txt
    └── frontend/
        ├── src/app/                             # 9 Next.js pages (/, /documents, /transform, /review, /vision, /rag, /models, /evaluation, /datasets)
        ├── tests/                               # Jest component tests (12/12)
        └── package.json
```

---

## Model Requirements & Locations

- **Vision Checkpoints** (`backend/models_cache/vision/`, total ~`28.9 MB`):
  - `yolo11n.pt` (5.35 MB) — Ultralytics COCO (`motorcycle`, `person`)
  - `helmet-11s.pt` (18.31 MB) — `leeyunjai/yolo11-helmet` (`helmet`, `face` → `no_helmet`)
  - `license-plate-finetune-v1n.pt` (5.21 MB) — `morsetechlab/yolov11-license-plate-detection` (`number_plate`)
  - *(Optional)* Set `VISION_MODEL_PATH=/path/to/best.pt` in `.env` to use a single custom 5-class YOLO11s checkpoint instead.
- **Embeddings:** `sentence-transformers/all-MiniLM-L6-v2` (loaded locally from Hugging Face cache; falls back to TF-IDF lexical retrieval if unavailable).
- **OCR:** EasyOCR English models (`~/.EasyOCR/`).

---

## Installation & Quick Start

### 1. Configure Environment
```bash
cd Automated-Content-Transformation-Platform-main
cp .env.example .env
# Optional: set GROQ_API_KEY for cloud LLM synthesis; SQLite fallback runs with zero external DB setup.
```

### 2. Backend Setup & Dependencies (Python 3.12)
```bash
cd Automated-Content-Transformation-Platform-main/backend
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
```

### 3. Frontend Setup & Dependencies (Node.js)
```bash
cd Automated-Content-Transformation-Platform-main/frontend
npm ci
```

### 4. Start Backend (Port 8000)
```bash
cd Automated-Content-Transformation-Platform-main/backend
./venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/api/health`, `/api/vision/health`, `/api/rag/health`

### 5. Start Frontend (Port 3000)
```bash
cd Automated-Content-Transformation-Platform-main/frontend
npm run dev
```
- Open `http://localhost:3000` (includes `/vision` and `/rag`).

---

## Demo & Screenshots

> **Screenshots Placeholder:** Visual captures are not bundled in the repository. Add UI screenshots under `docs/screenshots/` and link them below before publishing.

### Core Demonstration Workflows
1. **Document Processing & NLP Transformation (`/documents`, `/transform`, `/review`):** Upload PDF/DOCX/TXT documents or paste text, inspect traceable chunks, generate Executive Summaries, Public Advisories, Social Posts, or FAQs, and review atomic factual verification.
2. **Image Analysis Using Computer Vision (`/vision`):** Upload traffic or street images to run the 3-stage YOLO11 detector (`yolo11n` + `helmet-11s` + `license-plate-finetune-v1n`) and view annotated bounding-box evidence.
3. **Helmet Detection & Vehicle/Plate Analysis (`/vision`):** Inspect spatial Rider ↔ Motorcycle ↔ Helmet/No-Helmet ↔ Number Plate associations with explicit uncertainty handling (`INSUFFICIENT_EVIDENCE`, `UNCERTAIN`).
4. **OCR Extraction (`/vision`):** Run EasyOCR on detected number-plate crops or via standalone OCR mode, displaying confidence scores, low-confidence flags, and `UNREADABLE` fallbacks.
5. **Video Analysis & Evidence Generation (`/vision`):** Upload MP4/MOV/AVI clips for configurable frame-interval sampling, timestamped observation timelines, and downloadable `annotated.mp4` evidence.
6. **Hybrid RAG with Citations (`/rag`):** Query indexed documents and Vision/OCR records using TF-IDF (`0.4`) + local `all-MiniLM-L6-v2` embeddings (`0.6`) with source citations and `FactVerifier` checks.
7. **Multimodal Queries (`/rag`):** Ask combined questions spanning uploaded policy documents and analyzed image/video evidence, with automatic rejection (`INSUFFICIENT_EVIDENCE`) when evidence is absent.

---

## Testing

```bash
# Backend (from Automated-Content-Transformation-Platform-main/)
./backend/venv/bin/pytest backend/tests/ -v

# Frontend (from frontend/)
npx tsc --noEmit --incremental false
npm run lint
npx jest
npm run build
```

---

## Known Limitations & Disclaimer

- **OCR Accuracy:** EasyOCR without region-specific plate-grammar postprocessing can confuse visually similar characters (`0`/`O`, `1`/`I`, `2`/`Z`, `5`/`S`); measured `85.0%` character accuracy and `0/4` exact full-string matches on synthetic plates.
- **Video Sampling:** Video analysis samples every *N*th frame (`frame_interval=15` by default) without cross-frame object tracking IDs.
- **Cloud LLM & DB:** Runs on SQLite fallback and deterministic local RAG synthesis when `DATABASE_URL` (PostgreSQL) and `GROQ_API_KEY` are not configured.
- **Prototype Security:** API endpoints do not enforce user authentication/RBAC; deploy only in trusted environments.
- **Human-in-the-Loop:** Vision violation assessments and OCR outputs are decision-support aids and require human verification before any enforcement action.
