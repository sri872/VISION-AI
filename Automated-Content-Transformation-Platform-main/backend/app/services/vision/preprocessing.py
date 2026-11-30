import io
import os
from typing import Tuple, Dict, Any, List
import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from app.core.exceptions import AppException

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MAX_IMAGE_DIMENSION = 2560

CLASS_COLORS = {
    "motorcycle": (56, 189, 248),     # sky blue
    "rider": (168, 85, 247),          # purple
    "helmet": (34, 197, 94),          # green
    "no_helmet": (239, 68, 68),       # red
    "number_plate": (250, 204, 21),   # yellow
}


class VisionValidationError(AppException):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(status_code=status_code, code="VISION_VALIDATION_ERROR", detail=detail)


def validate_and_decode_image(
    filename: str,
    content_bytes: bytes,
    max_size_mb: int = 15,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Validates image extension, size, and decodes bytes into an RGB numpy array.
    Resizes oversized images while preserving aspect ratio.
    """
    if not content_bytes:
        raise VisionValidationError("Uploaded image file is empty.")

    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in SUPPORTED_IMAGE_EXTENSIONS:
        raise VisionValidationError(
            f"Unsupported image format '{ext or 'unknown'}'. "
            f"Supported formats: {', '.join(sorted(SUPPORTED_IMAGE_EXTENSIONS))}."
        )

    size_mb = len(content_bytes) / (1024 * 1024)
    if size_mb > max_size_mb:
        raise VisionValidationError(
            f"Image size ({size_mb:.2f} MB) exceeds maximum limit of {max_size_mb} MB.",
            status_code=413,
        )

    try:
        with Image.open(io.BytesIO(content_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(content_bytes)) as img:
            rgb_img = img.convert("RGB")
            orig_w, orig_h = rgb_img.size
            if orig_w == 0 or orig_h == 0:
                raise VisionValidationError("Image has zero width or height.")

            resized = False
            scale = 1.0
            max_dim = max(orig_w, orig_h)
            if max_dim > MAX_IMAGE_DIMENSION:
                scale = MAX_IMAGE_DIMENSION / float(max_dim)
                new_w = max(1, int(round(orig_w * scale)))
                new_h = max(1, int(round(orig_h * scale)))
                rgb_img = rgb_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                resized = True

            arr = np.array(rgb_img, dtype=np.uint8)
    except VisionValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as e:
        raise VisionValidationError(f"Corrupt or unreadable image file: {e}")

    meta = {
        "original_width": orig_w,
        "original_height": orig_h,
        "processed_width": int(arr.shape[1]),
        "processed_height": int(arr.shape[0]),
        "resized": resized,
        "scale_factor": round(scale, 4),
        "size_bytes": len(content_bytes),
    }
    return arr, meta


def preprocess_plate_crop(
    rgb_image: np.ndarray,
    bbox: List[float],
    upscale_factor: int = 2,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Clamps bounding box to image bounds, crops RGB region, converts to grayscale,
    and upscales using cubic interpolation for OCR.
    """
    h, w = rgb_image.shape[:2]
    x1 = max(0, min(w - 1, int(round(bbox[0]))))
    y1 = max(0, min(h - 1, int(round(bbox[1]))))
    x2 = max(0, min(w, int(round(bbox[2]))))
    y2 = max(0, min(h, int(round(bbox[3]))))

    crop_w = x2 - x1
    crop_h = y2 - y1
    if crop_w < 4 or crop_h < 4:
        return np.empty((0, 0), dtype=np.uint8), {
            "valid_crop": False,
            "crop_width": crop_w,
            "crop_height": crop_h,
        }

    crop_rgb = rgb_image[y1:y2, x1:x2]
    gray = cv2.cvtColor(crop_rgb, cv2.COLOR_RGB2GRAY)
    if upscale_factor > 1:
        gray = cv2.resize(
            gray,
            (crop_w * upscale_factor, crop_h * upscale_factor),
            interpolation=cv2.INTER_CUBIC,
        )

    return gray, {
        "valid_crop": True,
        "clamped_bbox": [x1, y1, x2, y2],
        "crop_width": crop_w,
        "crop_height": crop_h,
        "grayscale": True,
        "upscale_factor": upscale_factor,
    }


def render_annotated_image(
    rgb_image: np.ndarray,
    detections: List[Dict[str, Any]],
) -> bytes:
    """Draws detection bounding boxes and labels onto a copy of the RGB image and returns PNG bytes."""
    bgr = cv2.cvtColor(rgb_image.copy(), cv2.COLOR_RGB2BGR)
    for det in detections:
        x1, y1, x2, y2 = [int(round(v)) for v in det["bbox"]]
        cls_name = det["class_name"]
        conf = det["confidence"]
        rgb_color = CLASS_COLORS.get(cls_name, (148, 163, 184))
        bgr_color = (rgb_color[2], rgb_color[1], rgb_color[0])

        cv2.rectangle(bgr, (x1, y1), (x2, y2), bgr_color, 2)
        label = f"{cls_name} {conf:.2f}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        label_y = max(th + 6, y1)
        cv2.rectangle(bgr, (x1, label_y - th - 6), (x1 + tw + 6, label_y), bgr_color, -1)
        cv2.putText(
            bgr,
            label,
            (x1 + 3, label_y - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (15, 23, 42),
            1,
            cv2.LINE_AA,
        )

    ok, encoded = cv2.imencode(".png", bgr)
    if not ok:
        raise VisionValidationError("Failed to encode annotated image.", status_code=500)
    return encoded.tobytes()
