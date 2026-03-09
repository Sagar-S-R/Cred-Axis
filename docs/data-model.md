# CredAxis — Data Model

## Entity Relationship Diagram

```mermaid
erDiagram
    Application ||--o{ DecisionVersion : "has versions"
    Application ||--o{ AgentStepLog : "has steps"
    Application ||--o{ ChatMessage : "has messages"
    Application }o--|| DecisionVersion : "active_version_id"
    DecisionVersion ||--o{ RiskFeature : "has features"
    DecisionVersion }o--o| DecisionVersion : "parent_version"
```

---

## Table: `applications`

Central entity. One row per loan application. The `thread_id` = `id` (used as LangGraph + Redis key).

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | UUID (PK) | No | Unique application ID |
| `thread_id` | VARCHAR | No | Mirror of `id`; used as LangGraph thread key |
| `company_name` | VARCHAR | No | Borrower company name |
| `pan_number` | VARCHAR | No | PAN (unique index) |
| `requested_loan_amount` | NUMERIC | No | Requested amount in INR |
| `loan_purpose` | TEXT | Yes | Free-text purpose |
| `contact_email` | VARCHAR | Yes | CFO / contact email |
| `document_paths` | JSON | No | Array of file paths |
| `status` | ENUM | No | See `ApplicationStatus` below |
| `progress_stage` | ENUM | Yes | Current pipeline stage |
| `active_version_id` | UUID (FK) | Yes | → `decision_versions.id` |
| `metadata_json` | JSON | Yes | Arbitrary extra fields |
| `created_at` | TIMESTAMP | No | UTC, server default now() |
| `updated_at` | TIMESTAMP | No | UTC, updated on every write |

**Indexes:** `pan_number` (unique), `status`, `created_at DESC`

### `ApplicationStatus` Enum

| Value | Meaning |
|---|---|
| `INITIALIZED` | Application created; analysis not started |
| `PROCESSING` | Agentic pipeline running |
| `AWAITING_HITL` | Pipeline paused; awaiting human input |
| `SCORED` | Pipeline complete; score available |
| `UNDER_REVIEW` | Officer is reviewing the score |
| `APPROVED` | Loan approved |
| `REJECTED` | Loan rejected |
| `FAILED` | Pipeline failed; can retry |

### `AnalysisProgressStage` Enum

| Value | Node |
|---|---|
| `DOCUMENT_DETECTION` | document_detection |
| `EXTRACTION` | extraction |
| `VALIDATION` | validation |
| `RESEARCH` | research |
| `QUALITATIVE` | qualitative |
| `FEATURE_ENGINEERING` | feature_engineering |
| `RISK_SCORING` | risk_engine_node |
| `CAM_GENERATION` | cam_generation |

---

## Table: `decision_versions`

Immutable audit trail of every scoring run. Never deleted. Branching is supported via `parent_version`.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | UUID (PK) | No | Version ID |
| `application_id` | UUID (FK) | No | → `applications.id` CASCADE |
| `version_number` | INTEGER | No | Sequential per application (1, 2, 3…) |
| `status` | ENUM | No | See `VersionStatus` below |
| `composite_score` | FLOAT | Yes | 0–1 risk score |
| `grade` | VARCHAR | Yes | "AAA" .. "CCC" |
| `interest_rate` | FLOAT | Yes | Recommended lending rate |
| `approved_limit` | NUMERIC | Yes | Recommended loan amount |
| `full_risk_output` | JSON | Yes | Complete `calculate_risk()` output |
| `cam_summary` | JSON | Yes | Full CAM dict |
| `feature_snapshot` | JSON | Yes | Feature values used for this version |
| `weight_config_snapshot` | JSON | Yes | Weight config at time of scoring |
| `modification_summary` | JSON | Yes | What changed from parent version |
| `parent_version` | INTEGER | Yes | Version number of parent (control mode) |
| `rejection_reason` | TEXT | Yes | Analyst rejection note |
| `requires_human` | BOOLEAN | No | Whether HITL was triggered |
| `human_reason` | TEXT | Yes | Why HITL was triggered |
| `created_at` | TIMESTAMP | No | UTC |
| `updated_at` | TIMESTAMP | No | UTC |

**Unique constraint:** `(application_id, version_number)`

**Indexes:** `application_id`, `status`, `created_at DESC`

### `VersionStatus` Enum

| Value | Meaning |
|---|---|
| `PENDING` | Score computed; awaiting officer decision |
| `APPROVED` | Officer approved this version |
| `REJECTED` | Officer rejected this version |

---

## Table: `agent_step_logs`

Per-node execution log for every graph run. One row per node per run.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | BIGINT (PK) | No | Auto-increment |
| `application_id` | UUID (FK) | No | → `applications.id` CASCADE |
| `version_number` | INTEGER | Yes | Version being produced |
| `node_name` | VARCHAR | No | LangGraph node name |
| `status` | VARCHAR | No | `"SUCCESS"` or `"ERROR"` |
| `execution_time_ms` | INTEGER | Yes | Wall-clock milliseconds |
| `input_summary` | JSON | Yes | Key subset of node input |
| `output_summary` | JSON | Yes | Key subset of node output |
| `error_message` | TEXT | Yes | Exception message on failure |
| `created_at` | TIMESTAMP | No | UTC |

**Index:** `(application_id, created_at)`

---

## Table: `risk_features`

One row per feature per version. Supports querying individual feature trends across versions.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | BIGINT (PK) | No | Auto-increment |
| `version_id` | UUID (FK) | No | → `decision_versions.id` CASCADE |
| `application_id` | UUID | No | Denormalized for query convenience |
| `feature_name` | VARCHAR | No | e.g. `"debt_equity_ratio"` |
| `raw_value` | JSON | No | `{"v": 1.45}` (wrapped to avoid type ambiguity) |
| `normalized_value` | FLOAT | Yes | Post-normalizer value |
| `weight` | FLOAT | Yes | Weight used |
| `contribution` | FLOAT | Yes | `normalized * weight` |
| `created_at` | TIMESTAMP | No | UTC |

**Unique constraint:** `(version_id, feature_name)`

---

## Table: `chat_messages`

Officer ↔ System chat history per application.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `id` | BIGINT (PK) | No | Auto-increment |
| `application_id` | UUID (FK) | No | → `applications.id` CASCADE |
| `role` | ENUM | No | `OFFICER` or `SYSTEM` |
| `content` | TEXT | No | Message body |
| `version_triggered` | INTEGER | Yes | Version number created by this message |
| `metadata_json` | JSON | Yes | Extra fields (officer_id, etc.) |
| `created_at` | TIMESTAMP | No | UTC |

**Index:** `(application_id, created_at)`

### `ChatRole` Enum

| Value | Meaning |
|---|---|
| `OFFICER` | Message from loan officer |
| `SYSTEM` | System-generated response |

---

## Notes

- All `TIMESTAMP` columns use `server_default=func.now()` and are **UTC**.
- All foreign keys use `ondelete="CASCADE"` — deleting an application removes all its versions, steps, features, and chat history.
- `feature_snapshot` and `weight_config_snapshot` in `decision_versions` are stored at write time so the version is self-contained and reproducible even if the weight config changes later.
