// ─── Application Types ────────────────────────────────────────────────────────

export type ApplicationStatus =
  | "INITIALIZED"
  | "PROCESSING"
  | "AWAITING_HITL"
  | "SCORED"
  | "UNDER_REVIEW"
  | "APPROVED"
  | "REJECTED"
  | "FAILED";

export type ProgressStage =
  | "DOCUMENT_DETECTION"
  | "EXTRACTION"
  | "VALIDATION"
  | "RESEARCH"
  | "QUALITATIVE"
  | "FEATURE_ENGINEERING"
  | "SCORING"
  | "CAM_GENERATION"
  | "COMPLETE"
  | "FAILED"
  | null;

export type Application = {
  application_id: string;
  company_name: string;
  created_by: string;
  pan_number: string | null;
  contact_email: string | null;
  requested_loan_amount: number | null;
  loan_purpose: string | null;
  document_paths: string[] | null;
  status: ApplicationStatus;
  active_version: number | null;
  thread_id: string;
  analysis_progress_stage: ProgressStage;
  hitl_reason: string | null;
  created_at: string;
  updated_at: string;
};

// ─── Step Log Types ───────────────────────────────────────────────────────────

export type StepLog = {
  step_id: string;
  application_id: string;
  version_number: number | null;
  agent_name: string;
  input_snapshot: Record<string, unknown> | null;
  output_snapshot: Record<string, unknown> | null;
  confidence_score: number | null;
  requires_human: boolean;
  execution_time_ms: number | null;
  error_message: string | null;
  created_at: string;
};

// ─── Version Types ────────────────────────────────────────────────────────────

export type VersionStatus = "PENDING" | "APPROVED" | "REJECTED";

export type DecisionVersion = {
  version_id: string;
  application_id: string;
  version_number: number;
  parent_version: number | null;
  modified_features: Record<string, unknown> | null;
  risk_score: number | null;
  interest_rate: number | null;
  approved_limit: number | null;
  risk_grade: string | null;
  full_risk_output: Record<string, unknown> | null;
  feature_snapshot: Record<string, unknown> | null;
  status: VersionStatus;
  created_by: string;
  created_at: string;
};

// ─── Chat Types ───────────────────────────────────────────────────────────────

export type ChatRole = "officer" | "system";

export type ChatMessage = {
  message_id: string;
  application_id: string;
  role: ChatRole;
  content: string;
  created_at: string;
};

// ─── Feature Keys ─────────────────────────────────────────────────────────────

export type FeatureKey =
  | "debt_equity_ratio"
  | "interest_coverage_ratio"
  | "current_ratio"
  | "dscr"
  | "promoter_holding"
  | "revenue_growth_rate"
  | "ebitda_margin"
  | "qualitative_adjustment";

export const ALL_FEATURE_KEYS: FeatureKey[] = [
  "debt_equity_ratio",
  "interest_coverage_ratio",
  "current_ratio",
  "dscr",
  "promoter_holding",
  "revenue_growth_rate",
  "ebitda_margin",
  "qualitative_adjustment",
];
