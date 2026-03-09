# CredAxis — Agentic Execution Layer

## Overview

The agentic layer orchestrates all document intelligence and LLM-based processing using **LangGraph `StateGraph`**. It sits entirely within the backend — the REST API triggers it and receives back a validated `AgentExecutionResult`, but has no knowledge of graph internals.

---

## Shared State

All nodes read from and write to a single `CreditAppState` Pydantic model:

```python
class CreditAppState(BaseModel):
    application_id: str
    raw_documents: list[str]           # file paths
    extracted_data: dict               # raw LLM/OCR extraction
    structured_features: dict          # post-validation feature dict
    external_intel: dict               # Gemini research output
    qualitative_signals: dict          # keyword-based sentiment
    risk_output: dict | None           # scoring result
    cam_summary: dict | None           # CAM narrative
    version_number: int
    modification_object: dict | None   # control-mode overrides
    flags: list[str]                   # anomaly flags
    requires_human: bool
    human_reason: str | None
    current_node: str
    execution_log: list[dict]          # per-node timing log
```

---

## Three Graphs

### 1. Initial Graph — Full Pipeline

```mermaid
graph LR
    START --> document_detection
    document_detection --> extraction
    extraction -->|confidence < threshold| INTERRUPT["END (HITL)"]
    extraction -->|confidence OK| validation
    validation --> research
    research --> qualitative
    qualitative --> feature_engineering
    feature_engineering -->|validation fails| INTERRUPT2["END (HITL)"]
    feature_engineering -->|validated| risk_engine
    risk_engine --> cam_generation
    cam_generation --> END
```

Triggered by: `service_start_analysis()` as a background task.

### 2. Control Graph — Parameter Override

```mermaid
graph LR
    START --> control_interpreter
    control_interpreter --> feature_engineering
    feature_engineering --> risk_engine
    risk_engine --> END
```

Triggered by: `service_run_control_mode()` or `chat_service` when officer modifies assumptions.

### 3. Resume Graph — HITL Continuation

```mermaid
graph LR
    START --> resume_node
    resume_node --> feature_engineering
    feature_engineering --> risk_engine
    risk_engine --> cam_generation
    cam_generation --> END
```

Triggered by: `service_resume_hitl()` after analyst submits correction payload.

---

## Node Specifications

### `document_detection`
- **Input**: `state.raw_documents` (list of file paths)
- **Logic**: Checks file extension + PyMuPDF page type to classify `digital` vs `scanned`
- **Output**: `state.extracted_data["document_type"]`
- **No LLM calls**

### `extraction`
- **Input**: Document paths + document type
- **Digital path**: PyMuPDF text extraction → Gemini structured JSON
- **Scanned path**: pdf2image → OpenCV preprocessing → Tesseract OCR → Gemini structured JSON
- **Retry**: Up to `MAX_RETRY_LLM` (2) on `JSONDecodeError`
- **HITL trigger**: `confidence < OCR_CONFIDENCE_THRESHOLD`
- **Mock fallback**: Returns deterministic mock data if Gemini unavailable (dev mode)
- **Output**: `state.extracted_data` with financial fields + `confidence` score

### `validation`
- **Input**: `state.extracted_data`
- **Logic**: Pure deterministic calculations (no LLM):
  - Debt/Equity check
  - Interest Coverage Ratio check
  - Capacity utilization vs. reported revenue
  - Cash flow volatility
- **Output**: `state.extracted_data` enriched with anomaly `flags`
- **No HITL trigger** (anomalies are recorded as flags, not blockers)

### `research`
- **Input**: Company name, GST number, promoter names
- **Logic**: Gemini prompt for external intelligence → structured JSON
- **Output fields**: `promoter_risk_score`, `regulatory_risk_score`, `negative_news_flag`, `litigation_count`, `gst_bank_mismatch_percent`, `industry_outlook`
- **Mock fallback**: Returns neutral scores if Gemini unavailable
- **Retry**: 2 retries on JSON parse failure

### `qualitative`
- **Input**: `state.external_intel` + `state.extracted_data`
- **Logic**: Keyword matching against management quality, sector outlook, audit quality signals → aggregated `qualitative_adjustment` float in `[-0.1, +0.1]`
- **No LLM** (pure keyword map for determinism)
- **Output**: `state.qualitative_signals`

### `feature_engineering`
- **Input**: extracted_data + external_intel + qualitative_signals
- **Logic**:
  1. Merges all sources into a flat feature dict
  2. Applies hardcoded defaults for missing non-critical features
  3. Calls `validate_features()` from risk engine
- **HITL trigger**: `validate_features()` raises `ValueError` (missing required features)
- **Output**: `state.structured_features` — ready for risk engine

### `risk_engine_node`
- **Input**: `state.structured_features`
- **Logic**: Calls `calculate_risk(features, config, requested_limit)` — pure function
- **No fallback**: Risk engine failure is non-recoverable (raises exception → `FAILED` status)
- **Output**: `state.risk_output`

### `cam_generation`
- **Input**: `state.risk_output` + `state.structured_features` + application metadata
- **Logic**: Gemini prompt → structured CAM sections (executive summary, key strengths, risk factors, recommendation)
- **Template fallback**: If Gemini unavailable, generates CAM from `risk_output` fields using heuristic helper functions `_derive_strengths()` / `_derive_risks()`
- **Output**: `state.cam_summary` (dict) + saved file via `storage`

### `control_interpreter`
- **Input**: `state.modification_object` (officer intent — structured or free-text)
- **Logic**:
  1. If structured dict with known feature keys → apply directly
  2. If free-text `officer_instruction` → Gemini parses → feature key-value dict
  3. Filters to `ALLOWED_FEATURES` whitelist (prevents injection of computed fields)
- **Output**: `state.structured_features` updated with officer overrides

### `resume_node`
- **Input**: `state.modification_object` (analyst correction payload)
- **Logic**: Merges correction values into `state.structured_features`, clears `requires_human`, records resume event in `execution_log`
- **Output**: Updated `state.structured_features` + `requires_human = False`

---

## HITL Interrupt Mechanism

```python
def _should_interrupt(state: CreditAppState) -> str:
    if state.requires_human:
        return "interrupt"   # → END
    return "continue"        # → next node
```

This conditional edge is added after `extraction` and `feature_engineering` in the initial graph. When `"interrupt"` is returned:
- The graph exits at `END`
- `AgentExecutor` returns `result.requires_human = True`
- `application_service` sets status to `AWAITING_HITL`
- The response to the frontend includes `human_reason`

---

## Checkpointing

`AgentExecutor` uses a Redis-backed LangGraph checkpointer when Redis is available:

```python
try:
    checkpointer = RedisSaver(redis_client)
except Exception:
    checkpointer = MemorySaver()  # fallback for local dev without Redis
```

The `thread_id` passed to `graph.invoke(config={"configurable": {"thread_id": application_id}})` ties checkpoint state to the application, enabling resume after process restart.

---

## Output Contract

All three graphs produce a result validated against `AgentExecutionResult`:

```python
class AgentExecutionResult(BaseModel):
    application_id: str
    risk_output: RiskOutput
    cam_summary: dict
    features_used: FeatureVector
    requires_human: bool
    human_reason: str | None
    execution_log: list[dict]
    version_number: int
```

`AgentExecutor._validate_result()` calls `AgentExecutionResult.model_validate(state.to_output_contract())` and raises `ValueError` if the contract is violated — preventing corrupted results from being persisted as versions.
