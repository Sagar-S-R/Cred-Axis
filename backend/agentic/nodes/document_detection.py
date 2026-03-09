"""
Node 1: document_detection_node

Detects whether documents are digital or scanned.
Updates state.flags["doc_type"] per document.
No extraction happens here.
"""
from __future__ import annotations

import os

from agentic.state import CreditAppState
from utils.logger import get_logger

logger = get_logger(__name__)


def document_detection_node(state: CreditAppState) -> CreditAppState:
    """
    Classifies each document as 'digital' or 'scanned'.

    Detection heuristic:
    - If path ends in .pdf and file size > threshold → check if text-extractable
    - Mock: detect by filename suffix or magic bytes.
    """
    logger.info(f"[{state.application_id}] Running document_detection_node")

    doc_types: dict[str, str] = {}
    for doc_path in state.raw_documents:
        # Simple heuristic: files marked with '_scanned' are scanned;
        # everything else is treated as digital
        if _is_scanned(doc_path):
            doc_types[doc_path] = "scanned"
        else:
            doc_types[doc_path] = "digital"

    updated_flags = {**state.flags, "doc_type": doc_types}
    return state.model_copy(update={
        "flags": updated_flags,
        "current_node": "document_detection",
        "execution_log": state.execution_log + ["document_detection"],
    })


def _is_scanned(path: str) -> bool:
    """
    Heuristic: a file is considered scanned if:
    - Filename includes '_scanned' OR '_scan'
    - Extension is .tiff / .tif / .png (common scan formats)
    """
    lower = os.path.basename(path).lower()
    return (
        "_scanned" in lower
        or "_scan" in lower
        or lower.endswith(".tiff")
        or lower.endswith(".tif")
    )
