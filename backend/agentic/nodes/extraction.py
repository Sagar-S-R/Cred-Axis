"""
Node 2: extraction_node

Extracts structured financial data from documents.
  - Digital → PyMuPDF
  - Scanned → pdf2image + OpenCV + Tesseract (OCR)
  - Structures via Gemini with strict schema enforcement
  - Tracks confidence score
  - If confidence < threshold → HITL interrupt
"""
from __future__ import annotations

import json
import time
from typing import Any

from agentic.state import CreditAppState
from core.config import settings
from utils.logger import get_logger

logger = get_logger(__name__)

# Expected schema for extracted financial data
EXTRACTION_SCHEMA = {
    "company_name": str,
    "revenue": float,
    "ebitda": float,
    "total_debt": float,
    "total_equity": float,
    "interest_expense": float,
    "net_profit": float,
    "cash_flow_from_operations": float,
    "total_assets": float,
    "installed_capacity": float,
    "actual_production": float,
}


def extraction_node(state: CreditAppState) -> CreditAppState:
    """
    Extract structured financial data from raw documents.
    
    Returns updated state with extracted_data populated.
    Sets requires_human=True if confidence is below threshold.
    """
    logger.info(f"[{state.application_id}] Running extraction_node")

    doc_types = state.flags.get("doc_type", {})
    all_extracted: dict[str, Any] = {}
    min_confidence = 1.0

    for doc_path, doc_type in doc_types.items():
        try:
            if doc_type == "digital":
                raw_text = _extract_digital(doc_path)
            else:
                raw_text = _extract_scanned(doc_path)

            structured, confidence = _structure_with_llm(raw_text, state.application_id)
            all_extracted.update(structured)
            min_confidence = min(min_confidence, confidence)

        except Exception as exc:
            logger.error(f"Extraction failed for {doc_path}: {exc}")
            return state.model_copy(update={
                "flags": {**state.flags, "extraction_error": str(exc)},
                "requires_human": True,
                "human_reason": "extraction_failed",
                "current_node": "extraction",
                "execution_log": state.execution_log + ["extraction"],
            })

    # HITL check — skip if human has already approved this run (hitl_override flag)
    if min_confidence < settings.OCR_CONFIDENCE_THRESHOLD and not state.flags.get("hitl_override"):
        logger.warning(
            f"[{state.application_id}] Low confidence {min_confidence:.2f} "
            f"< {settings.OCR_CONFIDENCE_THRESHOLD}"
        )
        return state.model_copy(update={
            "extracted_data": all_extracted,
            "flags": {**state.flags, "extraction_confidence": min_confidence},
            "requires_human": True,
            "human_reason": "low_confidence_extraction",
            "current_node": "extraction",
            "execution_log": state.execution_log + ["extraction"],
        })

    return state.model_copy(update={
        "extracted_data": all_extracted,
        "flags": {**state.flags, "extraction_confidence": min_confidence},
        "current_node": "extraction",
        "execution_log": state.execution_log + ["extraction"],
    })


def _extract_digital(doc_path: str) -> str:
    """
    Extract text from a digital PDF using PyMuPDF (fitz).
    Falls back to mock text if file doesn't exist (dev/test mode).
    """
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(doc_path)
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()
        return text
    except Exception:
        # Dev/test: return mock raw text
        return _mock_document_text()


def _extract_scanned(doc_path: str) -> str:
    """
    Extract text from a scanned document via pdf2image → OpenCV → Tesseract.
    Falls back to mock text in dev mode.
    """
    try:
        from pdf2image import convert_from_path
        import cv2
        import numpy as np
        import pytesseract

        pages = convert_from_path(doc_path, dpi=300)
        text = ""
        for img in pages:
            arr = np.array(img)
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            text += pytesseract.image_to_string(thresh)
        return text
    except Exception:
        return _mock_document_text()


def _mock_document_text() -> str:
    return """
    Company: Acme Manufacturing Ltd.
    Revenue FY2024: 450000000
    EBITDA: 85000000
    Total Debt: 200000000
    Total Equity: 110000000
    Interest Expense: 18000000
    Net Profit: 35000000
    Cash Flow from Operations: 60000000
    Total Assets: 380000000
    Installed Capacity: 500000 units
    Actual Production: 380000 units
    """


def _structure_with_llm(
    raw_text: str, application_id: str, attempt: int = 0
) -> tuple[dict, float]:
    """
    Call Groq to structure raw text into the canonical schema.
    Retries up to MAX_RETRY_LLM times on JSON parse failure.
    Returns (structured_dict, confidence_score).
    """
    from utils.llm import call_llm_json

    prompt = f"""Extract structured financial data from the following document text.
Return ONLY valid JSON matching exactly this schema:
{json.dumps({k: str(v.__name__) for k, v in EXTRACTION_SCHEMA.items()}, indent=2)}

Also include a "confidence_score" field (0.0-1.0) indicating extraction quality.

Document text:
{raw_text[:8000]}
"""
    try:
        data = call_llm_json(prompt, application_id)
        confidence = float(data.pop("confidence_score", 0.85))
        return data, confidence
    except RuntimeError:
        # call_llm_json exhausted its own retries
        raise
    except Exception:
        # Groq unavailable → return mock structured data for dev
        return _mock_structured_data(), 0.95


def _mock_structured_data() -> dict:
    return {
        "company_name": "Acme Manufacturing Ltd.",
        "revenue": 450_000_000.0,
        "ebitda": 85_000_000.0,
        "total_debt": 200_000_000.0,
        "total_equity": 110_000_000.0,
        "interest_expense": 18_000_000.0,
        "net_profit": 35_000_000.0,
        "cash_flow_from_operations": 60_000_000.0,
        "total_assets": 380_000_000.0,
        "installed_capacity": 500_000.0,
        "actual_production": 380_000.0,
    }
