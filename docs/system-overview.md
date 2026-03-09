# CredAxis — System Overview

## What Is CredAxis?

CredAxis is an **AI-powered credit decisioning system** for corporate loans. It automates the extraction, validation, risk-scoring, and narrative generation steps that a bank's credit analyst would otherwise perform manually over several days.

A loan officer uploads a set of company documents (financials, MCA/GST data, promoter KYC). CredAxis:

1. **Detects** whether documents are digitally searchable or scanned images
2. **Extracts** structured financial ratios using OCR + LLM
3. **Validates** data consistency and flags anomalies (D/E mismatch, cash flow volatility)
4. **Researches** external signals (news, regulatory filings, GST data)
5. **Scores** risk using a deterministic weighted model
6. **Generates** a Credit Appraisal Memorandum (CAM) — a full PDF narrative
7. **Presents** results to the loan officer with explainability and simulation tools
8. **Allows** the officer to modify parameters and re-score ("control mode")
9. **Routes** uncertain cases to human review ("HITL flow")

---

## The Problem Being Solved

Traditional corporate credit assessment:
- Takes 5–10 business days for data collection and analyst review
- Is highly manual and subject to analyst bias
- Produces inconsistent risk ratings across branches
- Lacks end-to-end audit trails for regulatory audits

CredAxis reduces the analytical cycle to **minutes** while producing richer, more consistent analysis and maintaining a complete, immutable audit trail.

---

## Why Agentic?

Corporate credit documents are heterogeneous — PDFs, scanned images, Excel exports. No fixed schema works for all documents. The system needs to:

- **Reason** about which extraction strategy to use (digital vs. OCR)
- **Retry** and fall back when LLM JSON output is malformed
- **Route** control flow based on confidence thresholds (HITL triggers)
- **Maintain state** across multiple tool calls in a single workflow

LangGraph's `StateGraph` provides exactly this: a directed graph with conditional edges, shared state, and checkpoint-based resumability — without requiring the overhead of a fully autonomous agent.

---

## User Roles

| Role | Actions |
|---|---|
| **Loan Officer** | Upload documents, view scores, interact via chat, approve/reject versions |
| **Credit Analyst** | Review HITL-paused applications, provide correction payload, resume |
| **System** | Autonomous agentic execution, versioning, audit logging |

---

## Data Flow (Happy Path)

```
Officer uploads documents
        ↓
POST /applications                   → Creates Application (INITIALIZED)
POST /applications/{id}/start        → Triggers background analysis
        ↓
[Background Task]
  → document_detection
  → extraction (OCR/Gemini)
  → validation
  → external research (Gemini)
  → qualitative signals
  → feature engineering
  → risk scoring (pure math)
  → CAM generation (Gemini)
        ↓
Application status → SCORED
Active DecisionVersion created (v1)
        ↓
Officer reviews score + CAM
  → GET /applications/{id}/risk
  → GET /applications/{id}/cam
        ↓
Officer may:
  a) Approve → POST /versions/{id}/approve   → status APPROVED
  b) Reject  → POST /versions/{id}/reject    → status REJECTED
  c) Chat    → POST /applications/{id}/chat  → triggers control mode → new version
```

---

## Technology Choices

| Concern | Technology | Why |
|---|---|---|
| API server | FastAPI + Uvicorn | Async, fastest Python HTTP |
| Database | PostgreSQL 16 + asyncpg | ACID, JSON columns, full async |
| ORM / migrations | SQLAlchemy 2.0 + Alembic | Modern async ORM, safe migrations |
| Distributed lock | Redis 7 (SET NX EX) | Ultra-low latency advisory locks |
| Agentic orchestration | LangGraph 0.2 | Stateful graph with conditional routing |
| LLM | Google Gemini 1.5 Flash | Multimodal, fast, cost-effective |
| OCR | Tesseract + PyMuPDF + pdf2image | Open-source, production-grade |
| Schema validation | Pydantic v2 | Fastest Python validation, model config |
| Containerization | Docker Compose | Deterministic local + CI environment |

---

## Scope Boundaries (v1)

**In scope:**
- Corporate loans (₹1 Cr – ₹500 Cr)
- Indian financial ratios (DSCR, D/E, ICR, Current Ratio)
- GST + MCA document types
- English-language documents
- Single-currency (INR)

**Out of scope (v1):**
- Retail / personal loans
- Multi-currency portfolios
- Real-time bank statement parsing
- Credit bureau API integration (mocked as external research)
