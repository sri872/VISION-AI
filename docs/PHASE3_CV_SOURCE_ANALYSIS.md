# VISION AI — Phase 3: CV 471 Source Analysis

**Date:** 2026-11-30  
**Source Archive:** `/Users/srishanthbiradar/Downloads/CV 471.zip` (`26,859,286` bytes)

---

## 1. Available Source Material

Independent inspection of `CV 471.zip` confirms it contains **80 PNG image files** (`40` unique images after deduplicating identical copies), representing exported pages of an Architecture Reference document (`Version 1.0 | 16 November 2026`), contact sheets, and a summary slide (`slide-03.png`) for the **"Chained Helmet and Number Plate Violation Detection System"**.

**No executable source code, model weights, training notebooks, datasets, or validation CSVs are present in `CV 471.zip`.**

### Documented Artifacts Missing from Archive
- `app.py` (Streamlit runtime application)
- `best.pt` (~18 MB custom 5-class YOLO11s checkpoint)
- `Helmet_NumberPlate_Training.ipynb` (Kaggle training notebook)
- `requirements.txt` (Streamlit, Ultralytics, EasyOCR, OpenCV headless, NumPy, Pandas, Pillow)
- `sample_images/` (124-image dataset references, excluded due to unconfirmed license metadata)
- `results.csv` / validation plots (`Precision`, `Recall`, `mAP50`, `mAP50-95` explicitly marked **"Not supplied"** in Section 8.2 of the document)

---

## 2. Documented Architecture & Specifications

### Target Model & Five Classes
- **Detector:** Single fine-tuned **YOLO11s** (`yolo11s.pt` base, `imgsz=640`, confidence slider `0.05–0.95`, default `0.35`, 30 training epochs).
- **Canonical Classes:**
  - `0: motorcycle`
  - `1: rider`
  - `2: helmet`
  - `3: no_helmet`
  - `4: number_plate`

### Documented Spatial Association & Violation Logic
- **Rider ↔ Helmet:** Head-status (`helmet` / `no_helmet`) box center must lie within `0.58` rider widths horizontally from rider center, and from `-0.12` to `+0.58` rider heights vertically from rider top. Higher-confidence class wins if both match.
- **Rider ↔ Motorcycle:** Box IoU `>= 0.02`, or horizontal overlap / smaller box width `>= 0.25` with bounded vertical gap.
- **Number Plate ↔ Motorcycle:** Box IoU `>= 0.01`, or plate center within `0.75` motorcycle widths and `0.7` motorcycle heights of motorcycle center.
- **Violation Rule:** A plate read is violation-linked if it matches a motorcycle linked to a rider with a confirmed `no_helmet` detection.

### Documented OCR Pipeline
- **Engine:** EasyOCR English reader (`gpu=False`), detail output, no paragraph grouping.
- **Preprocessing:** Clamp box to image bounds → crop RGB → convert to grayscale → upscale `2x` with cubic interpolation.
- **Selection & Fallback:** Sort segments by confidence, join text, report highest segment confidence; return `Unreadable` if crop is too small or empty.

### Documented Workflows
- **Image:** Upload JPG/JPEG/PNG → Pillow RGB decode → YOLO11s inference → spatial association → optional EasyOCR on plate crops → annotated image + counts + tables.
- **Video:** Upload video → OpenCV decode → inference per frame, OCR every 5th frame → `mp4v` `.mp4` output + frame-level aggregate counts (no temporal tracking IDs).
- **Webcam:** Browser snapshot via Streamlit `camera_input` (not live streaming).

---

## 3. Recommended Implementation Strategy & Limitations

1. **Honest Model Strategy:** Because `best.pt` is missing, VISION AI must **not** fabricate weights or claim 5-class helmet detection accuracy. The `VisionDetector` must check for a configured custom 5-class checkpoint (`VISION_MODEL_PATH`) and report `MODEL_NOT_CONFIGURED` / `DETECTION_UNAVAILABLE` cleanly when absent, while allowing full image/video validation, standalone EasyOCR, and full end-to-end testing with injected/mocked detectors.
2. **Uncertainty-Aware Violation Logic:** Never classify a rider as violating simply because a `helmet` box was not detected; distinguish `CONFIRMED_VIOLATION` (confirmed `no_helmet` on rider), `NO_VIOLATION` (confirmed `helmet`), `UNCERTAIN`, `INSUFFICIENT_EVIDENCE`, and `MODEL_UNAVAILABLE`.
3. **Hardware:** Apple Silicon Mac without CUDA (`mps: False` in current PyTorch build); default to safe CPU execution (`gpu=False` for EasyOCR).
