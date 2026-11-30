import io
import os
import tempfile
import cv2
import numpy as np
import pytest
from PIL import Image
from fastapi.testclient import TestClient

from app.main import app
from app.core.exceptions import AppException
from app.services.vision.preprocessing import validate_and_decode_image, VisionValidationError
from app.services.vision.detector import VisionDetector, CANONICAL_CLASSES
from app.services.vision.ocr import PlateOCRService
from app.services.vision.violation_analyzer import analyze_frame_violations
from app.services.vision.video_processor import validate_video_upload
from app.services.vision.evidence import EvidenceStorage
from app.services.vision.service import VisionService, get_vision_service


def _make_png_bytes(width: int = 320, height: int = 240, color=(40, 80, 120)) -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_mp4_bytes(width: int = 160, height: int = 120, frames: int = 6) -> bytes:
    fd, path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    try:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(path, fourcc, 10.0, (width, height))
        for i in range(frames):
            frame = np.full((height, width, 3), (i * 30 % 255, 80, 140), dtype=np.uint8)
            writer.write(frame)
        writer.release()
        with open(path, "rb") as f:
            return f.read()
    finally:
        if os.path.exists(path):
            os.remove(path)


# ==============================================================================
# 1. UNIT TESTS (Preprocessing, Detector Unavailable, OCR, Violation, Evidence)
# ==============================================================================


class TestVisionPreprocessing:
    def test_valid_png_decode(self):
        data = _make_png_bytes(640, 480)
        arr, meta = validate_and_decode_image("sample.png", data)
        assert arr.shape == (480, 640, 3)
        assert meta["resized"] is False

    def test_empty_image_raises(self):
        with pytest.raises(VisionValidationError):
            validate_and_decode_image("empty.png", b"")

    def test_unsupported_extension_raises(self):
        with pytest.raises(VisionValidationError):
            validate_and_decode_image("doc.pdf", b"%PDF-1.4")

    def test_corrupt_image_raises(self):
        with pytest.raises(VisionValidationError):
            validate_and_decode_image("bad.jpg", b"not_an_image_payload")


class TestVisionDetectorStatus:
    def test_model_not_configured(self):
        det = VisionDetector(model_path="", chained_dir="")
        status = det.get_status()
        assert status["status"] == "MODEL_NOT_CONFIGURED"
        assert status["classes"] == CANONICAL_CLASSES
        arr = np.zeros((100, 100, 3), dtype=np.uint8)
        dets, meta = det.predict(arr)
        assert dets == []
        assert meta["model_status"] == "MODEL_NOT_CONFIGURED"

    def test_missing_checkpoint_file(self):
        det = VisionDetector(model_path="/nonexistent/path/best.pt", chained_dir="")
        assert det.get_status()["status"] == "MODEL_NOT_CONFIGURED"

    def test_unsupported_model_extension(self, tmp_path):
        bad_file = tmp_path / "model.onnx"
        bad_file.write_bytes(b"dummy")
        det = VisionDetector(model_path=str(bad_file), chained_dir="")
        assert det.get_status()["status"] == "UNSUPPORTED_MODEL"

    def test_real_chained_yolo11_model_loads_and_runs(self):
        chained_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "models_cache", "vision")
        )
        det = VisionDetector(model_path=None, chained_dir=chained_dir)
        status = det.get_status()
        assert status["status"] == "READY"
        assert status["classes"] == CANONICAL_CLASSES
        blank = np.zeros((320, 320, 3), dtype=np.uint8)
        dets, meta = det.predict(blank, confidence=0.35)
        assert meta["model_status"] == "READY"
        assert dets == []


class TestPlateOCRUnit:
    def test_tiny_crop_returns_unreadable(self):
        ocr = PlateOCRService()
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        res = ocr.read_plate_crop(img, [10, 10, 12, 12])
        assert res["is_unreadable"] is True
        assert res["plate_text"] == "UNREADABLE"

    def test_mocked_ocr_segments(self, monkeypatch):
        ocr = PlateOCRService()
        monkeypatch.setattr(
            ocr,
            "_run_easyocr",
            lambda arr: [{"text": "KA01AB1234", "confidence": 0.91, "bbox": [[0, 0], [50, 0], [50, 20], [0, 20]]}],
        )
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        res = ocr.read_plate_crop(img, [20, 40, 120, 80])
        assert res["is_unreadable"] is False
        assert res["plate_text"] == "KA01AB1234"
        assert res["confidence"] == 0.91
        assert res["low_confidence"] is False


class TestViolationLogic:
    def test_model_unavailable_assessment(self):
        res = analyze_frame_violations([], model_status="MODEL_NOT_CONFIGURED")
        assert len(res) == 1
        assert res[0]["status"] == "MODEL_UNAVAILABLE"

    def test_confirmed_violation_with_plate(self):
        detections = [
            {"class_id": 0, "class_name": "motorcycle", "confidence": 0.9, "bbox": [100, 120, 300, 320]},
            {"class_id": 1, "class_name": "rider", "confidence": 0.92, "bbox": [130, 40, 250, 260]},
            {"class_id": 3, "class_name": "no_helmet", "confidence": 0.85, "bbox": [165, 42, 215, 92]},
            {"class_id": 4, "class_name": "number_plate", "confidence": 0.88, "bbox": [170, 230, 230, 260]},
        ]
        ocr_map = {3: {"plate_text": "MH12DE1433", "confidence": 0.89}}
        res = analyze_frame_violations(detections, ocr_by_plate_index=ocr_map, model_status="READY")
        assert len(res) == 1
        assert res[0]["status"] == "CONFIRMED_VIOLATION"
        assert res[0]["helmet_status"] == "NO_HELMET"
        assert res[0]["plate_text"] == "MH12DE1433"

    def test_no_violation_with_helmet(self):
        detections = [
            {"class_id": 0, "class_name": "motorcycle", "confidence": 0.9, "bbox": [100, 120, 300, 320]},
            {"class_id": 1, "class_name": "rider", "confidence": 0.91, "bbox": [130, 40, 250, 260]},
            {"class_id": 2, "class_name": "helmet", "confidence": 0.87, "bbox": [165, 42, 215, 92]},
        ]
        res = analyze_frame_violations(detections, model_status="READY")
        assert len(res) == 1
        assert res[0]["status"] == "NO_VIOLATION"
        assert res[0]["helmet_status"] == "HELMET"

    def test_missing_helmet_is_not_violation(self):
        detections = [
            {"class_id": 0, "class_name": "motorcycle", "confidence": 0.9, "bbox": [100, 120, 300, 320]},
            {"class_id": 1, "class_name": "rider", "confidence": 0.91, "bbox": [130, 40, 250, 260]},
        ]
        res = analyze_frame_violations(detections, model_status="READY")
        assert len(res) == 1
        assert res[0]["status"] == "INSUFFICIENT_EVIDENCE"
        assert res[0]["helmet_status"] == "UNKNOWN"


class TestVideoValidationAndEvidence:
    def test_video_validation_rejects_empty_and_bad_ext(self):
        with pytest.raises(VisionValidationError):
            validate_video_upload("empty.mp4", b"")
        with pytest.raises(VisionValidationError):
            validate_video_upload("clip.txt", b"hello")

    def test_evidence_storage_blocks_traversal(self, tmp_path):
        store = EvidenceStorage(base_dir=str(tmp_path))
        with pytest.raises(AppException):
            store.get_artifact_path("../etc", "passwd")


# ==============================================================================
# 2. INTEGRATION TESTS (API + DB Persistence + Mocked Detector/OCR)
# ==============================================================================


class _MockDetector(VisionDetector):
    def __init__(self):
        self.model_path = "mock_best.pt"
        self._model = object()
        self._status = "READY"
        self._error = None
        self._model_name = "mock_yolo11s_5class.pt"

    def load(self) -> bool:
        return True

    def get_status(self):
        return {
            "status": "READY",
            "model_name": self._model_name,
            "error": None,
            "classes": CANONICAL_CLASSES,
            "device": "cpu",
            "mps_available": False,
            "cuda_available": False,
        }

    def predict(self, rgb_image: np.ndarray, confidence: float = 0.35):
        return [
            {"class_id": 0, "class_name": "motorcycle", "confidence": 0.91, "bbox": [50.0, 60.0, 260.0, 220.0]},
            {"class_id": 1, "class_name": "rider", "confidence": 0.90, "bbox": [90.0, 20.0, 200.0, 190.0]},
            {"class_id": 3, "class_name": "no_helmet", "confidence": 0.84, "bbox": [120.0, 22.0, 170.0, 65.0]},
            {"class_id": 4, "class_name": "number_plate", "confidence": 0.88, "bbox": [130.0, 170.0, 190.0, 200.0]},
        ], {"model_status": "READY", "model_name": self._model_name, "error": None, "device": "cpu"}


class _MockOCR(PlateOCRService):
    def is_available(self) -> bool:
        return True

    def _run_easyocr(self, image_array: np.ndarray):
        return [{"text": "DL01AB9999", "confidence": 0.88, "bbox": [[0, 0], [40, 0], [40, 15], [0, 15]]}]


class TestVisionAPI:
    def test_vision_health(self):
        with TestClient(app) as client:
            resp = client.get("/api/vision/health")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert "detector_status" in data
            assert data["detector_classes"] == CANONICAL_CLASSES

    def test_analyze_image_when_model_unconfigured(self, tmp_path):
        unconfigured_service = VisionService(
            detector=VisionDetector(model_path="", chained_dir=""),
            ocr_service=_MockOCR(),
            evidence_storage=EvidenceStorage(base_dir=str(tmp_path)),
        )
        app.dependency_overrides[get_vision_service] = lambda: unconfigured_service
        try:
            with TestClient(app) as client:
                resp = client.post(
                    "/api/vision/analyze/image",
                    files={"file": ("traffic.png", _make_png_bytes(), "image/png")},
                )
                assert resp.status_code == 201
                body = resp.json()
                assert body["processing_status"] == "DEGRADED"
                assert body["model_status"] == "MODEL_NOT_CONFIGURED"
                assert body["detections"] == []
                assert body["violations"][0]["status"] == "MODEL_UNAVAILABLE"
        finally:
            app.dependency_overrides.clear()

    def test_analyze_image_video_ocr_and_evidence_mocked(self, tmp_path):
        mocked_service = VisionService(
            detector=_MockDetector(),
            ocr_service=_MockOCR(),
            evidence_storage=EvidenceStorage(base_dir=str(tmp_path)),
        )
        app.dependency_overrides[get_vision_service] = lambda: mocked_service
        try:
            with TestClient(app) as client:
                # 1. Image Analysis
                img_resp = client.post(
                    "/api/vision/analyze/image",
                    files={"file": ("rider.png", _make_png_bytes(), "image/png")},
                )
                assert img_resp.status_code == 201
                img_data = img_resp.json()
                assert img_data["processing_status"] == "COMPLETED"
                assert len(img_data["detections"]) == 4
                assert img_data["ocr_results"][0]["plate_text"] == "DL01AB9999"
                assert img_data["violations"][0]["status"] == "CONFIRMED_VIOLATION"
                assert len(img_data["evidence_artifacts"]) == 1

                # Evidence retrieval
                ev_resp = client.get(f"/api/vision/analyses/{img_data['id']}/evidence?artifact=annotated.png")
                assert ev_resp.status_code == 200
                assert ev_resp.headers["content-type"].startswith("image/png")

                # 2. Standalone OCR
                ocr_resp = client.post(
                    "/api/vision/ocr",
                    files={"file": ("plate.png", _make_png_bytes(160, 60), "image/png")},
                )
                assert ocr_resp.status_code == 201
                assert ocr_resp.json()["ocr_results"][0]["plate_text"] == "DL01AB9999"

                # 3. Video Analysis
                vid_resp = client.post(
                    "/api/vision/analyze/video",
                    files={"file": ("clip.mp4", _make_mp4_bytes(), "video/mp4")},
                    data={"frame_interval": "3"},
                )
                assert vid_resp.status_code == 201
                vid_data = vid_resp.json()
                assert vid_data["analysis_type"] == "VIDEO"
                assert vid_data["summary"]["sampled_frames"] >= 1
                assert len(vid_data["timeline"]) >= 1

                # 4. List & Get
                list_resp = client.get("/api/vision/analyses")
                assert list_resp.status_code == 200
                assert len(list_resp.json()) >= 3

                get_resp = client.get(f"/api/vision/analyses/{img_data['id']}")
                assert get_resp.status_code == 200
                assert get_resp.json()["id"] == img_data["id"]
        finally:
            app.dependency_overrides.clear()
