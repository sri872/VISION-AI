import os
import re
from typing import Dict, Any, Optional

from app.core.config import get_settings
from app.core.exceptions import AppException

SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class EvidenceStorage:
    """Manages safe, UUID-scoped evidence artifact storage without exposing filesystem paths."""

    def __init__(self, base_dir: Optional[str] = None):
        settings = get_settings()
        self.base_dir = os.path.abspath(base_dir or settings.VISION_EVIDENCE_DIR)
        os.makedirs(self.base_dir, exist_ok=True)

    def _safe_analysis_dir(self, analysis_id: str) -> str:
        if not SAFE_NAME_RE.match(analysis_id):
            raise AppException(status_code=400, code="INVALID_ANALYSIS_ID", detail="Invalid analysis ID format.")
        target = os.path.abspath(os.path.join(self.base_dir, analysis_id))
        if not target.startswith(self.base_dir + os.sep):
            raise AppException(status_code=403, code="PATH_TRAVERSAL_BLOCKED", detail="Invalid evidence path.")
        os.makedirs(target, exist_ok=True)
        return target

    def save_artifact(
        self,
        analysis_id: str,
        artifact_name: str,
        data: bytes,
        content_type: str,
    ) -> Dict[str, Any]:
        if not SAFE_NAME_RE.match(artifact_name):
            raise AppException(status_code=400, code="INVALID_ARTIFACT_NAME", detail="Invalid artifact name.")
        adir = self._safe_analysis_dir(analysis_id)
        file_path = os.path.abspath(os.path.join(adir, artifact_name))
        if not file_path.startswith(adir + os.sep):
            raise AppException(status_code=403, code="PATH_TRAVERSAL_BLOCKED", detail="Invalid artifact path.")

        with open(file_path, "wb") as f:
            f.write(data)

        return {
            "name": artifact_name,
            "content_type": content_type,
            "size_bytes": len(data),
            "url": f"/api/vision/analyses/{analysis_id}/evidence?artifact={artifact_name}",
        }

    def get_artifact_path(self, analysis_id: str, artifact_name: str) -> str:
        if not SAFE_NAME_RE.match(analysis_id) or not SAFE_NAME_RE.match(artifact_name):
            raise AppException(status_code=400, code="INVALID_ARTIFACT_REQUEST", detail="Invalid evidence request.")
        adir = os.path.abspath(os.path.join(self.base_dir, analysis_id))
        file_path = os.path.abspath(os.path.join(adir, artifact_name))
        if not file_path.startswith(adir + os.sep) or not os.path.exists(file_path):
            raise AppException(status_code=404, code="EVIDENCE_NOT_FOUND", detail="Requested evidence artifact not found.")
        return file_path
