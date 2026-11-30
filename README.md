# 🚀 VISION AI

### Unified Multimodal AI Platform for Content Transformation, Computer Vision, OCR & Hybrid RAG

VISION AI is an integrated artificial intelligence platform combining document intelligence, NLP-based content transformation, computer vision, OCR, video analysis, and Retrieval-Augmented Generation (RAG) into a unified workspace.

---

## 🌟 Features

### 📄 Document Intelligence
- Upload and process PDF, DOCX, TXT documents, and URLs.
- Document ingestion and traceable chunking.
- Extract and organize information from source documents.

### 🧠 NLP Content Transformation
- Generate summaries, FAQs, public advisories, and social-media content.
- Multiple transformation approaches:
  - Extractive NLP
  - TF-IDF
  - TextRank
  - Transformer-based models
  - Optional cloud LLM integration
- Content evaluation and factual verification.

### 👁️ Computer Vision
- Automated object detection pipeline.
- Motorcycle and rider detection.
- Helmet and no-helmet analysis.
- Number plate detection.
- Annotated visual evidence.

### 🔎 OCR — Optical Character Recognition
- Extract text from detected number plates.
- Confidence-based OCR results.
- Low-confidence detection and uncertainty handling.
- Unreadable text fallback.

### 🎥 Video Analysis
- Video frame sampling and analysis.
- Timestamped observations.
- Annotated video evidence generation.
- Video-based visual analysis.

### 📚 Hybrid RAG Knowledge Assistant
- Query uploaded documents and visual evidence.
- Hybrid retrieval combining:
  - TF-IDF lexical retrieval
  - Semantic embeddings
- Source-grounded responses.
- Citations and evidence provenance.
- Factual verification and insufficient-evidence handling.

---

## 🛠️ Technology Stack

| Component | Technologies |
|---|---|
| Backend | FastAPI, Uvicorn, Pydantic |
| Frontend | Next.js 14, React 18, TypeScript |
| Styling | Tailwind CSS |
| Database | PostgreSQL, SQLite fallback |
| Computer Vision | YOLO11, OpenCV, Pillow |
| OCR | EasyOCR |
| NLP | TextRank, TF-IDF, Transformers |
| Deep Learning | PyTorch, Hugging Face |
| RAG | Sentence Transformers, TF-IDF |
| Testing | pytest, Jest, React Testing Library |

---

## 🏗️ Architecture

```text
                   ┌───────────────────────────┐
                   │       VISION AI          │
                   │    Unified AI Platform   │
                   └─────────────┬─────────────┘
                                 │
          ┌──────────────────────┼──────────────────────┐
          │                      │                      │
          ▼                      ▼                      ▼
 ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
 │ Document & NLP  │   │ Computer Vision │   │   Hybrid RAG    │
 │ Transformation  │   │   & OCR Engine  │   │ Knowledge System│
 └────────┬────────┘   └────────┬────────┘   └────────┬────────┘
          │                     │                     │
          ▼                     ▼                     ▼
  ┌──────────────┐      ┌──────────────┐      ┌──────────────┐
  │ PDF / DOCX   │      │ Images /     │      │ Semantic +   │
  │ TXT / URLs   │      │ Videos       │      │ Lexical      │
  └──────────────┘      └──────────────┘      │ Retrieval    │
                                               └──────┬───────┘
                                                      │
                                                      ▼
                                           ┌──────────────────┐
                                           │ Grounded Answers │
                                           │ & Source Evidence│
                                           └──────────────────┘
```

---

## 📁 Project Structure

```text
VISION-AI/
│
├── README.md
│
├── docs/
│   ├── Project Reports
│   ├── Audit Reports
│   └── Acceptance Documentation
│
└── Automated-Content-Transformation-Platform-main/
    │
    ├── backend/
    │   ├── app/
    │   │   ├── api/
    │   │   ├── core/
    │   │   ├── db/
    │   │   ├── ml/
    │   │   ├── schemas/
    │   │   └── services/
    │   │       ├── vision/
    │   │       └── rag/
    │   │
    │   ├── tests/
    │   └── requirements.txt
    │
    └── frontend/
        ├── src/
        ├── tests/
        └── package.json
```

---

## ⚙️ Installation

### Prerequisites

- Python 3.12
- Node.js
- npm
- Git

---

### 1️⃣ Clone the Repository

```bash
git clone https://github.com/sri872/VISION-AI.git
cd VISION-AI
```

### 2️⃣ Configure Environment

```bash
cd Automated-Content-Transformation-Platform-main
cp .env.example .env
```

Configure optional environment variables as required.

---

### 3️⃣ Backend Setup

```bash
cd backend
python3 -m venv venv
```

Install dependencies:

```bash
./venv/bin/pip install -r requirements.txt
```

---

### 4️⃣ Frontend Setup

```bash
cd ../frontend
npm ci
```

---

## ▶️ Running the Application

### Start Backend

From the backend directory:

```bash
./venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend:

```text
http://127.0.0.1:8000
```

API Documentation:

```text
http://127.0.0.1:8000/docs
```

### Start Frontend

From the frontend directory:

```bash
npm run dev
```

Frontend:

```text
http://localhost:3000
```

---

## 🧪 Testing

### Backend Tests

```bash
./backend/venv/bin/pytest backend/tests/ -v
```

### Frontend Type Checking

```bash
npx tsc --noEmit --incremental false
```

### Frontend Linting

```bash
npm run lint
```

### Frontend Tests

```bash
npx jest
```

### Production Build

```bash
npm run build
```

---

## 🎯 Demonstration Workflows

1. **Document Processing:** Upload documents and inspect extracted information.
2. **NLP Transformation:** Generate summaries, FAQs, advisories, and other content.
3. **Fact Verification:** Review factual claims against source material.
4. **Image Analysis:** Analyze images using the computer-vision pipeline.
5. **Helmet Detection:** Inspect rider and helmet-related detections.
6. **Number Plate Analysis:** Detect plates and extract text using OCR.
7. **Video Analysis:** Process video frames and generate annotated evidence.
8. **Hybrid RAG:** Ask questions using indexed documents and visual evidence.
9. **Multimodal Querying:** Combine document information and visual-analysis results in knowledge queries.

---

## 📊 Project Status

**Status: Completed · Tested · Accepted · Frozen for Demonstration**

The project has undergone integration, testing, validation, and final acceptance checks.

The repository includes source code, test suites, technical documentation, and project acceptance reports.

---

## ⚠️ Limitations

- OCR results can contain character-recognition errors.
- Video processing uses frame sampling rather than continuous object tracking.
- Some features require optional external model/API configuration.
- The application is a demonstration/prototype and does not implement production-grade authentication and role-based access control.
- Computer-vision outputs should be reviewed by humans before consequential decisions.

---

## 🔐 Responsible Use

VISION AI is intended for educational, research, analysis, and demonstration purposes.

AI-generated outputs, OCR results, detections, and factual assessments should be independently verified before being used for consequential decisions.

---

## 👨‍💻 Author

**Srishanth Biradar**

B.Tech — Computer Science and Engineering

---

## ⭐ Support

If you find this project interesting, consider giving the repository a ⭐ on GitHub.

**Repository:** https://github.com/sri872/VISION-AI

---

*VISION AI — Bringing Document Intelligence, Computer Vision, and Knowledge Retrieval Together.*
