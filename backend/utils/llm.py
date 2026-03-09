"""
Groq LLM factory — single place every node imports from.

Usage:
    from utils.llm import get_llm, call_llm_json

    llm = get_llm()                         # ChatGroq instance
    result = call_llm_json(prompt, schema)   # returns parsed dict
"""
from __future__ import annotations

import json
import re
from typing import Any

from utils.logger import get_logger

logger = get_logger(__name__)


def get_llm(temperature: float = 0.0):
    """Return a configured ChatGroq instance."""
    from langchain_groq import ChatGroq
    from core.config import settings

    return ChatGroq(
        api_key=settings.GROQ_API_KEY,
        model=settings.GROQ_MODEL,
        temperature=temperature,
    )


def call_llm_json(
    prompt: str,
    application_id: str = "unknown",
    attempt: int = 0,
    max_retries: int = 2,
) -> dict[str, Any]:
    """
    Call Groq and parse the response as JSON.
    Retries up to max_retries times on JSON parse failure.
    Raises RuntimeError if all retries fail.
    """
    from core.config import settings
    llm = get_llm()

    try:
        response = llm.invoke(prompt)
        raw = response.content.strip()

        # Strip markdown code fences if present
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

        # Find the JSON object in the response
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            return json.loads(match.group())

        return json.loads(raw)

    except json.JSONDecodeError:
        if attempt < max_retries:
            logger.warning(
                f"[{application_id}] Groq returned invalid JSON, retry {attempt + 1}"
            )
            return call_llm_json(prompt, application_id, attempt + 1, max_retries)
        raise RuntimeError(
            f"[{application_id}] Groq returned invalid JSON after {max_retries} retries"
        )
