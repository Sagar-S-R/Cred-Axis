# CredAxis — AI-Powered Corporate Credit Decisioning

> Automate the full credit assessment lifecycle for corporate loans: OCR extraction → risk scoring → CAM generation → human-in-the-loop review → approval.

---

## What It Does

CredAxis takes a set of company documents (financial statements, GST returns, MCA filings) and:

1. **Extracts** structured financial data using OCR + Gemini
2. **Validates** data consistency and flags anomalies
3. **Researches** external signals (regulatory, news, GST mismatch)
4. **Scores** credit risk using a deterministic weighted model
5. **Generates** a Credit Appraisal Memorandum (CAM)
6. **Supports** officer chat, parameter overrides (control mode), and HITL resumption
7. **Versions** every decision — full immutable audit trail

---

## Architecture at a Glance

```
FastAPI (REST API)
    ↓
Service Layer (business rules + Redis locking)
    ↓
Agentic Layer (LangGraph StateGraph — 8 nodes)
    ├── Document Detection
    ├── Extraction (OCR/Gemini)
    ├── Validation (pure deterministic)
    ├── External Research (Gemini)
    ├── Qualitative Signals
    ├── Feature Engineering
    ├── Risk Scoring Engine (pure math)
    └── CAM Generation (Gemini)
        ↓
PostgreSQL (applications, versions, features, steps, chat)
Redis (distributed locks + LangGraph checkpoints)
```

---

## Quick Start (Docker)

```bash
# 1. Clone and configure
cp backend/.env.example backend/.env
# Edit backend/.env — set GEMINI_API_KEY at minimum

# 2. Start all services
docker compose up --build

# 3. API is live at
curl http://localhost:8000/health
```

---

## Local Development (no Docker)

### Prerequisites
- Python 3.11+
- PostgreSQL 16 running locally
- Redis 7 running locally
- Tesseract OCR installed (`apt install tesseract-ocr` / `brew install tesseract`)

```bash
cd backend

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your local DB/Redis URLs and GEMINI_API_KEY

# Run migrations
alembic upgrade head

# Start the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

---

## Run Demo Script

```bash
cd backend

# Full end-to-end flow (create → start → poll → approve)
python scripts/demo_run.py

# Interactive mock application loader
python scripts/load_mock_application.py
```

---

## Run Tests

```bash
cd backend

# All tests
pytest

# Risk engine unit tests only
pytest risk_engine/tests/ -v

# API integration tests
pytest tests/test_api.py -v

# Locking tests
pytest tests/test_locking.py -v
```

---

## Key API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/applications` | Create application |
| `POST` | `/api/v1/applications/{id}/start` | Trigger analysis |
| `GET` | `/api/v1/applications/{id}/status` | Poll progress |
| `GET` | `/api/v1/applications/{id}/risk` | Get risk score + grade |
| `GET` | `/api/v1/applications/{id}/cam` | Get CAM narrative |
| `POST` | `/api/v1/applications/{id}/chat` | Officer instruction |
| `POST` | `/api/v1/applications/{id}/simulate` | What-if simulation |
| `POST` | `/api/v1/applications/{id}/hitl/resume` | Resume after HITL |
| `POST` | `/api/v1/versions/{id}/approve` | Approve decision |
| `POST` | `/api/v1/versions/{id}/reject` | Reject decision |

Full spec: [docs/api-spec.md](docs/api-spec.md)

---

## Example: Create and Score an Application

```bash
# 1. Create application
curl -X POST http://localhost:8000/api/v1/applications \
  -H "Content-Type: application/json" \
  -d '{
    "company_name": "Acme Industries Ltd",
    "pan_number": "AAACI1234A",
    "requested_loan_amount": 50000000,
    "loan_purpose": "Working capital expansion",
    "document_paths": ["/storage/acme/financials.pdf"]
  }'

# 2. Start analysis
curl -X POST http://localhost:8000/api/v1/applications/{id}/start

# 3. Poll status
curl http://localhost:8000/api/v1/applications/{id}/status

# 4. Get score (once status = SCORED)
curl http://localhost:8000/api/v1/applications/{id}/risk
```

**Example risk response:**
```json
{
  "composite_score": 0.71,
  "grade": "AA",
  "interest_rate": 0.1145,
  "approved_limit": 47500000,
  "top_risk_drivers": [
    {
      "feature": "debt_equity_ratio",
      "interpretation": "Moderate leverage (D/E=1.4)"
    }
  ]
}
```

---

## Environment Variables

See [backend/.env.example](backend/.env.example) (backend) and [frontend/.env.example](frontend/.env.example) (frontend) for all variables. Key ones:

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | Yes | Google Gemini API key |
| `DATABASE_URL` | Yes | PostgreSQL async DSN |
| `REDIS_URL` | Yes | Redis DSN |
| `BASE_INTEREST_RATE` | No | Lending base rate (default 0.10) |
| `OCR_CONFIDENCE_THRESHOLD` | No | HITL trigger threshold (default 0.75) |

---

## Documentation

| Document | Description |
|---|---|
| [docs/architecture.md](docs/architecture.md) | System diagram, layers, key decisions |
| [docs/system-overview.md](docs/system-overview.md) | Problem statement, user roles, data flow |
| [docs/backend-design.md](docs/backend-design.md) | Module layout, service layer, error handling |
| [docs/agentic-layer.md](docs/agentic-layer.md) | LangGraph graphs, all 10 nodes, contracts |
| [docs/risk-engine.md](docs/risk-engine.md) | Scoring formula, normalization, simulation |
| [docs/api-spec.md](docs/api-spec.md) | All endpoints with request/response examples |
| [docs/data-model.md](docs/data-model.md) | All 5 DB tables, enums, relationships |
| [docs/thread-lifecycle.md](docs/thread-lifecycle.md) | Status state machine, progress stages |
| [docs/hitl-flow.md](docs/hitl-flow.md) | HITL triggers, resume flow, audit trail |
| [docs/feature-definitions.md](docs/feature-definitions.md) | All 8 risk features defined |

---

## Tech Stack

- **FastAPI** + Uvicorn (async HTTP)
- **PostgreSQL 16** + SQLAlchemy 2.0 (async ORM)
- **Redis 7** (distributed locking + LangGraph checkpointing)
- **LangGraph** (agentic StateGraph orchestration)
- **Google Gemini 1.5 Flash** (extraction, research, CAM)
- **Tesseract OCR** + PyMuPDF + pdf2image (document processing)
- **Pydantic v2** (validation at all boundaries)
- **Alembic** (database migrations)
- **Docker Compose** (local + CI)

---

## Project Structure

```
CredAxis/
├── backend/
│   ├── core/          # Config, DB, Redis
│   ├── models/        # SQLAlchemy ORM models
│   ├── schemas/       # Pydantic schemas
│   ├── crud/          # DB operations
│   ├── services/      # Business logic
│   ├── api/           # REST endpoints
│   ├── agentic/       # LangGraph graphs + nodes
│   ├── risk_engine/   # Pure scoring math
│   ├── storage/       # File I/O abstraction
│   ├── utils/         # Logging, audit
│   ├── tests/         # Integration + unit tests
│   ├── alembic/       # DB migrations
│   └── scripts/       # Demo scripts
├── docs/              # Full technical documentation
├── docker-compose.yml
├── .env.example
└── pyproject.toml
```

---

## License

MIT — see [LICENSE](LICENSE)
