from typing import List, Dict, Any, Optional, Tuple


def _box_iou(a: List[float], b: List[float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0.0 else 0.0


def _box_center(box: List[float]) -> Tuple[float, float]:
    return (box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0


def _match_helmet_to_rider(
    rider_box: List[float],
    head_detections: List[Tuple[int, Dict[str, Any]]],
) -> Tuple[Optional[int], Optional[Dict[str, Any]], bool]:
    """
    CV 471 Rider-Helmet spatial rule:
    Head-status center within 0.58 rider widths horizontally of rider center,
    and between -0.12 and +0.58 rider heights from rider top.
    Returns (det_index, detection, is_ambiguous).
    """
    rx1, ry1, rx2, ry2 = rider_box
    rw = max(1.0, rx2 - rx1)
    rh = max(1.0, ry2 - ry1)
    rcx = (rx1 + rx2) / 2.0

    matches: List[Tuple[int, Dict[str, Any]]] = []
    for idx, det in head_detections:
        cx, cy = _box_center(det["bbox"])
        horiz_ok = abs(cx - rcx) <= 0.58 * rw
        vert_ok = (ry1 - 0.12 * rh) <= cy <= (ry1 + 0.58 * rh)
        if horiz_ok and vert_ok:
            matches.append((idx, det))

    if not matches:
        return None, None, False

    matches.sort(key=lambda item: item[1]["confidence"], reverse=True)
    best_idx, best_det = matches[0]
    ambiguous = False
    if len(matches) > 1:
        second_det = matches[1][1]
        if (
            second_det["class_name"] != best_det["class_name"]
            and abs(best_det["confidence"] - second_det["confidence"]) < 0.15
        ):
            ambiguous = True
    return best_idx, best_det, ambiguous


def _match_rider_to_motorcycle(
    rider_box: List[float],
    motorcycles: List[Tuple[int, Dict[str, Any]]],
) -> Optional[int]:
    """
    CV 471 Rider-Motorcycle rule:
    IoU >= 0.02, or horizontal overlap / smaller width >= 0.25 with bounded vertical gap.
    """
    rx1, ry1, rx2, ry2 = rider_box
    rw = max(1.0, rx2 - rx1)
    best_idx: Optional[int] = None
    best_score = -1.0

    for idx, moto in motorcycles:
        mx1, my1, mx2, my2 = moto["bbox"]
        mw = max(1.0, mx2 - mx1)
        mh = max(1.0, my2 - my1)
        iou = _box_iou(rider_box, moto["bbox"])
        horiz_overlap = max(0.0, min(rx2, mx2) - max(rx1, mx1))
        overlap_ratio = horiz_overlap / min(rw, mw)
        vert_gap = max(0.0, max(ry1 - my2, my1 - ry2))

        if iou >= 0.02 or (overlap_ratio >= 0.25 and vert_gap <= 0.5 * mh):
            score = iou + overlap_ratio * 0.5
            if score > best_score:
                best_score = score
                best_idx = idx
    return best_idx


def _match_plate_to_motorcycle(
    moto_box: List[float],
    plates: List[Tuple[int, Dict[str, Any]]],
) -> Optional[int]:
    """
    CV 471 Plate-Motorcycle rule:
    IoU >= 0.01, or plate center within 0.75 motorcycle widths and 0.70 motorcycle heights.
    """
    mx1, my1, mx2, my2 = moto_box
    mw = max(1.0, mx2 - mx1)
    mh = max(1.0, my2 - my1)
    mcx, mcy = _box_center(moto_box)

    best_idx: Optional[int] = None
    best_score = -1.0
    for idx, plate in plates:
        pbox = plate["bbox"]
        iou = _box_iou(moto_box, pbox)
        pcx, pcy = _box_center(pbox)
        in_proximity = abs(pcx - mcx) <= 0.75 * mw and abs(pcy - mcy) <= 0.70 * mh
        if iou >= 0.01 or in_proximity:
            score = iou + (1.0 if in_proximity else 0.0) * 0.5
            if score > best_score:
                best_score = score
                best_idx = idx
    return best_idx


def analyze_frame_violations(
    detections: List[Dict[str, Any]],
    ocr_by_plate_index: Optional[Dict[int, Dict[str, Any]]] = None,
    model_status: str = "READY",
    frame_index: Optional[int] = None,
    timestamp_sec: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Associates motorcycles, riders, helmet/no_helmet detections, and number plates.
    Never marks a rider as violating solely because no helmet was detected.
    """
    if model_status != "READY":
        return [{
            "rider_index": None,
            "motorcycle_index": None,
            "plate_index": None,
            "status": "MODEL_UNAVAILABLE",
            "helmet_status": "UNAVAILABLE",
            "confidence": 0.0,
            "plate_text": None,
            "plate_confidence": None,
            "rationale": (
                f"Detection model unavailable ({model_status}). "
                "No helmet or vehicle violation assessment can be made."
            ),
            "evidence_refs": [],
            "frame_index": frame_index,
            "timestamp_sec": timestamp_sec,
        }]

    ocr_map = ocr_by_plate_index or {}
    riders = [(i, d) for i, d in enumerate(detections) if d["class_name"] == "rider"]
    motorcycles = [(i, d) for i, d in enumerate(detections) if d["class_name"] == "motorcycle"]
    heads = [(i, d) for i, d in enumerate(detections) if d["class_name"] in ("helmet", "no_helmet")]
    plates = [(i, d) for i, d in enumerate(detections) if d["class_name"] == "number_plate"]

    if not riders:
        return []

    assessments: List[Dict[str, Any]] = []
    for rider_idx, rider_det in riders:
        moto_idx = _match_rider_to_motorcycle(rider_det["bbox"], motorcycles)
        head_idx, head_det, is_ambiguous = _match_helmet_to_rider(rider_det["bbox"], heads)

        plate_idx: Optional[int] = None
        if moto_idx is not None:
            plate_idx = _match_plate_to_motorcycle(detections[moto_idx]["bbox"], plates)

        plate_ocr = ocr_map.get(plate_idx) if plate_idx is not None else None
        plate_text = plate_ocr.get("plate_text") if plate_ocr else None
        plate_conf = plate_ocr.get("confidence") if plate_ocr else None

        evidence_refs = [f"rider#{rider_idx}"]
        if moto_idx is not None:
            evidence_refs.append(f"motorcycle#{moto_idx}")
        if head_idx is not None:
            evidence_refs.append(f"{head_det['class_name']}#{head_idx}")
        if plate_idx is not None:
            evidence_refs.append(f"number_plate#{plate_idx}")

        if head_det is None:
            status = "INSUFFICIENT_EVIDENCE"
            helmet_status = "UNKNOWN"
            conf = round(rider_det["confidence"] * 0.5, 4)
            rationale = (
                "Rider detected, but neither helmet nor no_helmet head-region box met spatial association thresholds. "
                "Missing helmet detection is not treated as a violation."
            )
        elif is_ambiguous:
            status = "UNCERTAIN"
            helmet_status = "UNKNOWN"
            conf = round(head_det["confidence"], 4)
            rationale = (
                "Both helmet and no_helmet detections matched the rider's head region with similar confidence. "
                "Human review required."
            )
        elif head_det["class_name"] == "no_helmet":
            helmet_status = "NO_HELMET"
            conf = round(head_det["confidence"], 4)
            if conf >= 0.70 and moto_idx is not None:
                status = "CONFIRMED_VIOLATION"
                rationale = (
                    f"Rider associated with motorcycle and no_helmet detection (conf={conf:.2f}). "
                    "Flagged for human verification."
                )
            elif conf >= 0.35:
                status = "POSSIBLE_VIOLATION"
                rationale = (
                    f"no_helmet detection matched rider (conf={conf:.2f})"
                    + (" without confirmed motorcycle link." if moto_idx is None else " with moderate confidence.")
                )
            else:
                status = "UNCERTAIN"
                rationale = f"Low-confidence no_helmet detection (conf={conf:.2f}); insufficient for violation call."
        else:
            helmet_status = "HELMET"
            conf = round(head_det["confidence"], 4)
            status = "NO_VIOLATION"
            rationale = f"Helmet detected on rider (conf={conf:.2f})."

        assessments.append({
            "rider_index": rider_idx,
            "motorcycle_index": moto_idx,
            "plate_index": plate_idx,
            "status": status,
            "helmet_status": helmet_status,
            "confidence": conf,
            "plate_text": plate_text,
            "plate_confidence": plate_conf,
            "rationale": rationale,
            "evidence_refs": evidence_refs,
            "frame_index": frame_index,
            "timestamp_sec": timestamp_sec,
        })

    return assessments
