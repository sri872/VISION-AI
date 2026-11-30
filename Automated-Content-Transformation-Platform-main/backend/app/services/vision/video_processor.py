import os
import tempfile
from typing import Dict, Any, List, Tuple, Optional
import cv2

from app.services.vision.preprocessing import VisionValidationError, render_annotated_image
from app.services.vision.detector import VisionDetector
from app.services.vision.ocr import PlateOCRService
from app.services.vision.violation_analyzer import analyze_frame_violations

SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


def validate_video_upload(filename: str, content_bytes: bytes, max_size_mb: int = 100) -> str:
    if not content_bytes:
        raise VisionValidationError("Uploaded video file is empty.")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in SUPPORTED_VIDEO_EXTENSIONS:
        raise VisionValidationError(
            f"Unsupported video format '{ext or 'unknown'}'. "
            f"Supported formats: {', '.join(sorted(SUPPORTED_VIDEO_EXTENSIONS))}."
        )
    size_mb = len(content_bytes) / (1024 * 1024)
    if size_mb > max_size_mb:
        raise VisionValidationError(
            f"Video size ({size_mb:.2f} MB) exceeds maximum limit of {max_size_mb} MB.",
            status_code=413,
        )
    return ext


def process_video_bytes(
    filename: str,
    content_bytes: bytes,
    detector: VisionDetector,
    ocr_service: PlateOCRService,
    confidence: float = 0.35,
    frame_interval: int = 15,
    max_size_mb: int = 100,
    max_duration_sec: int = 120,
    enable_ocr: bool = True,
    annotated_out_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validates and processes an uploaded video at a configurable frame interval.
    Generates an annotated MP4 only if frame decoding succeeds.
    """
    ext = validate_video_upload(filename, content_bytes, max_size_mb=max_size_mb)
    frame_interval = max(1, frame_interval)

    tmp_in = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
    try:
        tmp_in.write(content_bytes)
        tmp_in.flush()
        tmp_in.close()

        cap = cv2.VideoCapture(tmp_in.name)
        if not cap.isOpened():
            raise VisionValidationError("Could not open video file; codec may be unsupported or file is corrupt.")

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        if width <= 0 or height <= 0:
            cap.release()
            raise VisionValidationError("Video metadata missing valid frame dimensions.")

        effective_fps = fps if fps > 0.0 else 25.0
        estimated_duration = (total_frames / effective_fps) if total_frames > 0 else 0.0
        if estimated_duration > max_duration_sec:
            cap.release()
            raise VisionValidationError(
                f"Video duration ({estimated_duration:.1f}s) exceeds limit of {max_duration_sec}s.",
                status_code=413,
            )

        det_status = detector.get_status()
        model_status = det_status["status"]
        model_name = det_status.get("model_name")

        writer = None
        annotated_written = False
        if annotated_out_path and model_status == "READY":
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(annotated_out_path, fourcc, min(effective_fps, 10.0), (width, height))

        all_detections: List[Dict[str, Any]] = []
        all_ocr: List[Dict[str, Any]] = []
        all_violations: List[Dict[str, Any]] = []
        timeline: List[Dict[str, Any]] = []

        frame_idx = 0
        decoded_frames = 0
        sampled_frames = 0

        try:
            while True:
                ret, bgr_frame = cap.read()
                if not ret:
                    break
                decoded_frames += 1

                if frame_idx % frame_interval == 0:
                    sampled_frames += 1
                    ts_sec = round(frame_idx / effective_fps, 2)
                    rgb_frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)

                    frame_dets, det_meta = detector.predict(rgb_frame, confidence=confidence)
                    model_status = det_meta.get("model_status", model_status)
                    model_name = det_meta.get("model_name", model_name)

                    for d in frame_dets:
                        d["frame_index"] = frame_idx
                        d["timestamp_sec"] = ts_sec
                        all_detections.append(d)

                    ocr_by_plate: Dict[int, Dict[str, Any]] = {}
                    if enable_ocr and frame_dets:
                        for i, d in enumerate(frame_dets):
                            if d["class_name"] == "number_plate":
                                ocr_res = ocr_service.read_plate_crop(rgb_frame, d["bbox"])
                                ocr_res["frame_index"] = frame_idx
                                ocr_res["timestamp_sec"] = ts_sec
                                ocr_by_plate[i] = ocr_res
                                all_ocr.append(ocr_res)

                    frame_violations = analyze_frame_violations(
                        frame_dets,
                        ocr_by_plate_index=ocr_by_plate,
                        model_status=model_status,
                        frame_index=frame_idx,
                        timestamp_sec=ts_sec,
                    )
                    all_violations.extend(frame_violations)

                    timeline.append({
                        "frame_index": frame_idx,
                        "timestamp_sec": ts_sec,
                        "detection_count": len(frame_dets),
                        "violation_count": sum(
                            1 for v in frame_violations if v["status"] in ("CONFIRMED_VIOLATION", "POSSIBLE_VIOLATION")
                        ),
                        "ocr_plates": [o["plate_text"] for o in ocr_by_plate.values()],
                    })

                    if writer is not None and writer.isOpened():
                        ann_png = render_annotated_image(rgb_frame, frame_dets)
                        import numpy as np
                        arr = np.frombuffer(ann_png, dtype=np.uint8)
                        ann_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                        if ann_bgr is not None:
                            writer.write(ann_bgr)
                            annotated_written = True

                frame_idx += 1
        finally:
            cap.release()
            if writer is not None:
                writer.release()

        if decoded_frames == 0:
            if annotated_out_path and os.path.exists(annotated_out_path):
                os.remove(annotated_out_path)
            raise VisionValidationError("Video contains zero decodable frames.")

        if not annotated_written and annotated_out_path and os.path.exists(annotated_out_path):
            os.remove(annotated_out_path)

        return {
            "model_status": model_status,
            "model_name": model_name,
            "model_error": det_status.get("error"),
            "detections": all_detections,
            "ocr_results": all_ocr,
            "violations": all_violations,
            "timeline": timeline,
            "annotated_video_written": annotated_written,
            "summary": {
                "fps": round(effective_fps, 2),
                "total_frames_decoded": decoded_frames,
                "sampled_frames": sampled_frames,
                "frame_interval": frame_interval,
                "duration_sec": round(decoded_frames / effective_fps, 2),
                "width": width,
                "height": height,
                "total_detections": len(all_detections),
                "total_ocr_reads": len(all_ocr),
                "violation_events": sum(
                    1 for v in all_violations if v["status"] in ("CONFIRMED_VIOLATION", "POSSIBLE_VIOLATION")
                ),
                "note": "Frame-sampled observations without cross-frame temporal tracking.",
            },
        }
    finally:
        if os.path.exists(tmp_in.name):
            os.remove(tmp_in.name)
