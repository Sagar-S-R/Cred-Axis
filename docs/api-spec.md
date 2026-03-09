# CredAxis — API Specification

## Base URL

```
http://localhost:8000/api/v1
```

All responses are `application/json`. Timestamps are ISO 8601 UTC.

---

## Authentication

v1 uses no authentication (designed for internal hackathon demo). In production, add `Authorization: Bearer <JWT>` header to all routes.

---

## Endpoints

### Health

#### `GET /`
Root check.

**Response 200:**
```json
{"message": "CredAxis API is running", "version": "1.0.0"}
```

#### `GET /health`
Service health check.

**Response 200:**
```json
{
  "status": "healthy",
  "database": "connected",
  "redis": "connected",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

---

### Applications

#### `POST /api/v1/applications`

Create a new loan application.

**Request Body:**
```json
{
  "company_name": "Acme Industries Ltd",
  "pan_number": "AAACI1234A",
  "requested_loan_amount": 50000000,
  "loan_purpose": "Working capital expansion",
  "contact_email": "cfo@acme.com",
  "document_paths": [
    "/storage/app-123/financials.pdf",
    "/storage/app-123/gst-returns.pdf"
  ]
}
```

**Response 201:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "company_name": "Acme Industries Ltd",
  "pan_number": "AAACI1234A",
  "status": "INITIALIZED",
  "requested_loan_amount": 50000000,
  "active_version_id": null,
  "progress_stage": null,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

**Errors:**
- `422` — Validation error (missing required fields)

---

#### `GET /api/v1/applications`

List all applications with optional filters.

**Query Parameters:**
| Param | Type | Description |
|---|---|---|
| `status` | string | Filter by `ApplicationStatus` |
| `limit` | int | Max results (default 50) |
| `offset` | int | Pagination offset (default 0) |

**Response 200:** Array of `ApplicationSummary` objects.

---

#### `GET /api/v1/applications/{application_id}`

Get full application detail.

**Response 200:** Full `ApplicationResponse` with all fields.

**Errors:**
- `404` — Application not found

---

#### `POST /api/v1/applications/{application_id}/start`

Trigger agentic analysis. Runs as a background task; returns immediately.

**Response 202:**
```json
{
  "id": "550e8400-...",
  "status": "PROCESSING",
  ...
}
```

**Errors:**
- `404` — Application not found
- `409` — Analysis already in progress (status not `INITIALIZED` or `FAILED`)

---

#### `GET /api/v1/applications/{application_id}/status`

Lightweight status poll (for frontend progress tracking).

**Response 200:**
```json
{
  "application_id": "550e8400-...",
  "status": "PROCESSING",
  "progress_stage": "RISK_SCORING",
  "updated_at": "2024-01-15T10:31:45Z"
}
```

---

#### `GET /api/v1/applications/{application_id}/risk`

Get risk scoring result for the active version.

**Response 200:**
```json
{
  "application_id": "550e8400-...",
  "version_number": 1,
  "composite_score": 0.71,
  "grade": "AA",
  "interest_rate": 0.1145,
  "approved_limit": 47500000,
  "requested_limit": 50000000,
  "top_risk_drivers": [
    {
      "feature": "debt_equity_ratio",
      "normalized_value": 0.65,
      "weight": 0.20,
      "contribution": 0.13,
      "interpretation": "Moderate leverage (D/E=1.4)"
    }
  ],
  "grade_justification": "Grade AA assigned. Score 0.71 reflects solid coverage ratios with moderate leverage.",
  "feature_contributions": { ... },
  "feature_normalized_values": { ... }
}
```

**Errors:**
- `404` — Application not found or not yet scored

---

#### `GET /api/v1/applications/{application_id}/cam`

Download or preview the Credit Appraisal Memorandum.

**Response 200:**
```json
{
  "application_id": "550e8400-...",
  "version_number": 1,
  "executive_summary": "Acme Industries demonstrates strong debt service capability...",
  "key_strengths": ["DSCR of 1.8x", "Stable revenue growth of 12%"],
  "risk_factors": ["Elevated D/E ratio of 1.4x"],
  "recommendation": "Approve with standard covenants",
  "cam_file_path": "/storage/app-123/cam_v1.pdf",
  "generated_at": "2024-01-15T10:32:00Z"
}
```

---

#### `GET /api/v1/applications/{application_id}/steps`

Get per-node execution log for debugging / transparency.

**Response 200:** Array of `AgentStepLog` objects:
```json
[
  {
    "id": 1,
    "application_id": "550e8400-...",
    "node_name": "extraction",
    "status": "SUCCESS",
    "execution_time_ms": 3420,
    "input_summary": {"document_type": "digital"},
    "output_summary": {"confidence": 0.92},
    "error_message": null,
    "created_at": "2024-01-15T10:31:02Z"
  }
]
```

---

#### `POST /api/v1/applications/{application_id}/simulate`

Run a what-if simulation without creating a new version.

**Request Body:**
```json
{
  "modifications": {
    "debt_equity_ratio": 1.0,
    "dscr": 2.0
  }
}
```

**Response 200:**
```json
{
  "baseline_score": 0.54,
  "simulated_score": 0.68,
  "delta_score": 0.14,
  "baseline_grade": "BBB",
  "simulated_grade": "A",
  "grade_changed": true,
  "delta_interest_rate": -0.007,
  "delta_approved_limit": 5000000,
  "per_feature_results": { ... }
}
```

---

#### `POST /api/v1/applications/{application_id}/chat`

Send a natural-language instruction to the agent (triggers control mode).

**Request Body:**
```json
{
  "message": "Reduce the DSCR assumption to 1.5 to be conservative",
  "officer_id": "officer-42"
}
```

**Response 200:**
```json
{
  "reply": "Recalculated with DSCR=1.5. New grade: BBB (was A). Score dropped from 0.63 to 0.55.",
  "new_version_number": 2,
  "new_grade": "BBB",
  "new_score": 0.55
}
```

---

### Versions

#### `GET /api/v1/applications/{application_id}/versions`

List all decision versions for an application.

**Response 200:** Array of `DecisionVersionResponse`:
```json
[
  {
    "id": "v1-uuid",
    "application_id": "550e8400-...",
    "version_number": 1,
    "status": "APPROVED",
    "composite_score": 0.71,
    "grade": "AA",
    "parent_version": null,
    "created_at": "2024-01-15T10:32:00Z"
  },
  {
    "id": "v2-uuid",
    "version_number": 2,
    "status": "PENDING",
    "composite_score": 0.55,
    "grade": "BBB",
    "parent_version": 1,
    "created_at": "2024-01-15T10:45:00Z"
  }
]
```

---

#### `POST /api/v1/versions/{version_id}/approve`

Approve a decision version.

**Response 200:** Updated `DecisionVersionResponse` with `status: "APPROVED"`.

**Errors:**
- `404` — Version not found
- `409` — Application locked by another operation

---

#### `POST /api/v1/versions/{version_id}/reject`

Reject a decision version.

**Request Body (optional):**
```json
{"reason": "Risk appetite threshold not met for this quarter"}
```

**Response 200:** Updated `DecisionVersionResponse` with `status: "REJECTED"`.

---

### HITL

#### `POST /api/v1/applications/{application_id}/hitl/resume`

Resume a paused application after human review.

**Request Body:**
```json
{
  "corrections": {
    "debt_equity_ratio": 1.8,
    "dscr": 1.3
  },
  "analyst_note": "Verified financials — promoter has pledged personal assets",
  "analyst_id": "analyst-7"
}
```

**Response 200:**
```json
{
  "application_id": "550e8400-...",
  "new_version_number": 2,
  "status": "SCORED",
  "composite_score": 0.58,
  "grade": "BBB"
}
```

**Errors:**
- `400` — Application not in `AWAITING_HITL` status
- `409` — Application locked

---

## Common Error Responses

| Status | When |
|---|---|
| `400 Bad Request` | Business rule violation (wrong status for operation) |
| `404 Not Found` | Resource does not exist |
| `409 Conflict` | Redis lock held by another operation |
| `422 Unprocessable Entity` | Pydantic validation failure |
| `500 Internal Server Error` | Unhandled exception (details in logs) |

**Error Response Shape:**
```json
{
  "detail": "Human-readable error message"
}
```
