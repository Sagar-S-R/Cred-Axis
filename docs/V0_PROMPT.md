# CredAxis — Frontend Build Specification for v0

## Project Context

**CredAxis** is an AI-powered corporate loan credit decisioning platform. A loan officer uploads company financial documents; the backend runs an agentic pipeline (OCR → risk scoring → CAM generation) and returns a credit grade, interest rate, and narrative report. The frontend is the **loan officer dashboard** — the primary interface for submitting applications, watching analysis progress, reviewing scores, chatting with the AI, and approving or rejecting decisions.

---

## Tech Stack

- **Framework:** Next.js 14+ with App Router (`app/` directory)
- **Language:** TypeScript (strict mode)
- **Styling:** Tailwind CSS
- **Component library:** shadcn/ui (use shadcn components throughout — Button, Card, Badge, Dialog, Tabs, Table, Input, Textarea, Select, Progress, Skeleton, Toast/Sonner, Separator, ScrollArea, etc.)
- **Icons:** Lucide React
- **Charts:** Recharts (for score bar charts, radar chart, contribution breakdown)
- **HTTP client:** Native `fetch` wrapped in a thin `lib/api.ts` client
- **State:** React `useState` / `useReducer` + React Query (TanStack Query v5) for server state
- **Polling:** TanStack Query `refetchInterval` for live status updates
- **Forms:** React Hook Form + Zod for validation
- **Notifications:** Sonner (toast library)
- **Environment variable:** `NEXT_PUBLIC_API_URL` (e.g. `http://localhost:8000`)

---

## Visual Design Direction

- **Color scheme:** Dark navy/slate sidebar + clean white/light-gray main content area. Professional financial tool aesthetic, NOT consumer fintech.
- **Accent color:** Deep blue (`#1d4ed8`) for primary actions, amber (`#d97706`) for warnings/HITL alerts, green (`#16a34a`) for APPROVED, red (`#dc2626`) for REJECTED.
- **Grade colors:**
  - AAA → `#16a34a` (green)
  - AA → `#22c55e` (light green)
  - A → `#84cc16` (lime)
  - BBB → `#eab308` (yellow)
  - BB → `#f97316` (orange)
  - B → `#ef4444` (red)
  - CCC → `#7f1d1d` (dark red)
- **Status badge colors:**
  - INITIALIZED → slate
  - PROCESSING → blue (animated pulse)
  - AWAITING_HITL → amber (animated pulse)
  - SCORED → indigo
  - UNDER_REVIEW → purple
  - APPROVED → green
  - REJECTED → red
  - FAILED → red outline
- **Typography:** Inter font, financial data in monospace (`font-mono`)
- **Card style:** Rounded-xl, subtle shadow, white background on light-gray page bg

---

## API Integration

### Base setup — `lib/api.ts`

```ts
const BASE_URL = process.env.NEXT_PUBLIC_API_URL + "/api/v1";

async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(BASE_URL + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "Request failed");
  }
  return res.json();
}
```

Export typed functions for every endpoint (see below).

### All API Endpoints

```
BASE: http://localhost:8000/api/v1
```

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Health check |
| POST | `/applications` | Create application |
| GET | `/applications` | List applications (with ?status= filter) |
| GET | `/applications/{id}` | Full application detail |
| POST | `/applications/{id}/start` | Trigger analysis |
| GET | `/applications/{id}/status` | Poll progress (lightweight) |
| GET | `/applications/{id}/risk` | Get risk score for active version |
| GET | `/applications/{id}/cam` | Get CAM narrative |
| GET | `/applications/{id}/steps` | Get execution step logs |
| POST | `/applications/{id}/simulate` | Run what-if simulation |
| POST | `/applications/{id}/chat` | Send officer message |
| GET | `/applications/{id}/versions` | List all versions |
| POST | `/applications/{id}/hitl/resume` | Resume HITL-paused application |
| POST | `/versions/{version_id}/approve` | Approve a version |
| POST | `/versions/{version_id}/reject` | Reject a version |

### Key Response Shapes

**Application object:**
```ts
type Application = {
  id: string;
  company_name: string;
  pan_number: string;
  status: "INITIALIZED" | "PROCESSING" | "AWAITING_HITL" | "SCORED" | "UNDER_REVIEW" | "APPROVED" | "REJECTED" | "FAILED";
  requested_loan_amount: number;
  active_version_id: string | null;
  progress_stage: "DOCUMENT_DETECTION" | "EXTRACTION" | "VALIDATION" | "RESEARCH" | "QUALITATIVE" | "FEATURE_ENGINEERING" | "RISK_SCORING" | "CAM_GENERATION" | null;
  loan_purpose: string | null;
  contact_email: string | null;
  created_at: string;
  updated_at: string;
};
```

**Risk output:**
```ts
type RiskOutput = {
  application_id: string;
  version_number: number;
  composite_score: number;       // 0–1
  grade: "AAA" | "AA" | "A" | "BBB" | "BB" | "B" | "CCC";
  interest_rate: number;         // e.g. 0.1145 → display as 11.45%
  approved_limit: number;        // INR
  requested_limit: number;       // INR
  top_risk_drivers: Array<{
    feature: string;
    normalized_value: number;
    weight: number;
    contribution: number;
    interpretation: string;
  }>;
  grade_justification: string;
  feature_contributions: Record<string, number>;
  feature_normalized_values: Record<string, number>;
};
```

**Version object:**
```ts
type DecisionVersion = {
  id: string;
  application_id: string;
  version_number: number;
  status: "PENDING" | "APPROVED" | "REJECTED";
  composite_score: number;
  grade: string;
  interest_rate: number;
  approved_limit: number;
  parent_version: number | null;
  created_at: string;
};
```

**CAM object:**
```ts
type CAM = {
  application_id: string;
  version_number: number;
  executive_summary: string;
  key_strengths: string[];
  risk_factors: string[];
  recommendation: string;
  cam_file_path: string;
  generated_at: string;
};
```

**Step log:**
```ts
type StepLog = {
  id: number;
  node_name: string;
  status: "SUCCESS" | "ERROR" | "HITL_TRIGGERED";
  execution_time_ms: number;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  error_message: string | null;
  created_at: string;
};
```

---

## Routing / Page Structure

```
app/
├── layout.tsx                        # Root layout: sidebar + main area
├── page.tsx                          # Redirects to /applications
├── applications/
│   ├── page.tsx                      # Page 1: Applications List (Dashboard)
│   ├── new/
│   │   └── page.tsx                  # Page 2: New Application Form
│   └── [id]/
│       ├── layout.tsx                # App detail layout: header + tabs
│       ├── page.tsx                  # Redirects to /applications/[id]/overview
│       ├── overview/
│       │   └── page.tsx              # Page 3: Application Overview
│       ├── analysis/
│       │   └── page.tsx              # Page 4: Processing / Progress view
│       ├── score/
│       │   └── page.tsx              # Page 5: Risk Score & Explainability
│       ├── cam/
│       │   └── page.tsx              # Page 6: Credit Appraisal Memorandum
│       ├── simulate/
│       │   └── page.tsx              # Page 7: What-If Simulation
│       ├── chat/
│       │   └── page.tsx              # Page 8: Officer Chat / Control Mode
│       ├── versions/
│       │   └── page.tsx              # Page 9: Version History
│       └── hitl/
│           └── page.tsx              # Page 10: HITL Review Form
```

---

## Global Layout (`app/layout.tsx`)

**Left sidebar (fixed, ~240px wide, dark navy `#0f172a`):**
- CredAxis logo top-left (white text, small building/chart icon)
- Navigation links (icon + label):
  - Dashboard → `/applications`
  - New Application → `/applications/new`
- Bottom of sidebar: system status dot (green = API healthy, red = API down — poll `/health` every 30s)

**Main content area:** White/light-gray background, full height, scrollable.

**Top bar (inside main area, per-page):** Breadcrumb + optional page-level actions.

---

## Page 1 — Applications Dashboard (`/applications`)

**Purpose:** Overview of all loan applications. Entry point for loan officers.

### Layout
Two-column header stats row + filterable/sortable table below.

### Stats Row (4 KPI cards in a row)
Each card: icon, number, label, color accent.
- **Total Applications** — count of all
- **Processing** — count with status `PROCESSING` (blue, animated pulse on the number)
- **Awaiting Review** — count with status `AWAITING_HITL` (amber)
- **Approved This Month** — count with status `APPROVED` filtered to current month

### Filter Bar
- Status filter: dropdown multi-select (all statuses)
- Search: text input (searches company_name)
- Sort: dropdown (Newest first / Oldest first / Company A-Z)

### Applications Table

Columns:
1. **Company** — company_name in bold, PAN below in small gray monospace
2. **Requested Amount** — formatted as ₹X Cr / ₹X L (Indian format)
3. **Status** — colored badge matching status colors above
4. **Grade** — colored grade badge (AAA/AA/etc.) — empty if not scored yet
5. **Score** — composite_score as percentage with a mini horizontal bar (0-100% colored by grade color)
6. **Submitted** — relative date ("2 days ago")
7. **Actions** — "Review" button → navigates to `/applications/{id}/overview`

Table behavior:
- Rows with `PROCESSING` or `AWAITING_HITL` status should have a subtle left border highlight (blue/amber respectively)
- Empty state: illustration + "No applications yet. Create your first one." + button → `/applications/new`
- Loading state: 5 skeleton rows
- Pagination: 20 per page with Previous/Next

**API call:** `GET /applications?limit=20&offset=N` + TanStack Query

---

## Page 2 — New Application Form (`/applications/new`)

**Purpose:** Submit a new loan application.

### Layout
Centered form card (max-w-2xl), two-column grid for fields, full-width at bottom.

### Form Fields

**Section 1: Company Information**
- `company_name` — text input, required, label "Company Name"
- `pan_number` — text input, required, uppercase, pattern validation `[A-Z]{5}[0-9]{4}[A-Z]`, label "PAN Number"
- `contact_email` — email input, optional, label "CFO / Contact Email"

**Section 2: Loan Details**
- `requested_loan_amount` — number input with ₹ prefix, required, min ₹1,00,000, label "Loan Amount (₹)"
  - Helper text below showing the amount in words (e.g. "₹ 5,00,00,000 = Five Crore Rupees")
- `loan_purpose` — textarea, optional, label "Loan Purpose", placeholder "Working capital, machinery purchase, expansion..."

**Section 3: Documents**
- `document_paths` — file path input area. Since v1 doesn't have real file upload (backend expects paths), show a text area where officer can enter comma-separated file paths, OR show a drag-drop zone UI (cosmetic) with a list input for paths.
  - Label: "Document File Paths"
  - Helper: "Enter paths to uploaded documents (financials.pdf, gst-returns.pdf, etc.)"
  - Dynamic list: "Add another document" button adds another text input row. Each row has a remove (×) button.

### Validation (Zod)
- company_name: min 2 chars
- pan_number: regex `/^[A-Z]{5}[0-9]{4}[A-Z]$/`
- requested_loan_amount: `> 0`
- document_paths: at least 1 non-empty path

### Submit Button
Full-width, "Submit Application", shows spinner while loading.

### On Success
- Toast: "Application created successfully"
- Navigate to `/applications/{new_id}/overview`

**API call:** `POST /applications` with form data

---

## Page 3 — Application Overview (`/applications/[id]/overview`)

**Purpose:** High-level summary. Entry point after creation or for quick status check.

### Application Header (shared across all [id] tabs)
This header stays fixed at the top of the `[id]/layout.tsx`:
- Left: Company name (large, bold) | PAN in monospace below
- Center: Status badge (with animated pulse for PROCESSING/AWAITING_HITL)
- Right: Requested amount | "Version v{N}" if scored | Created date

Below the header: tab navigation bar linking to all sub-pages:
`Overview | Analysis Log | Risk Score | CAM | Simulation | Chat | Versions | HITL` (HITL tab only visible when status = `AWAITING_HITL`)

### Overview Content

**Two-column layout:**

Left column (60%):
- **Application Details card** — grid of key-value pairs:
  - Company Name
  - PAN Number
  - Loan Amount (₹-formatted)
  - Loan Purpose
  - Contact Email
  - Submitted Date
  - Last Updated

Right column (40%):
- **Current Status card** — large centered status badge + explanation text:
  - INITIALIZED: "Ready to start analysis. Click 'Start Analysis' to begin."
  - PROCESSING: "AI pipeline is running. Progress: {progress_stage} (animated spinner)"
  - AWAITING_HITL: "⚠ Human review required. {human_reason from status endpoint}" + "Go to HITL Review" button
  - SCORED: "Analysis complete. Grade: {grade badge} Score: {score%}" + "View Score →" button
  - APPROVED: "✓ Approved. Amount: ₹{approved_limit formatted}" 
  - REJECTED: "✗ Application rejected."
  - FAILED: "Pipeline failed. {error info}" + "Retry Analysis" button

**Action buttons below status card:**
- If INITIALIZED → "Start Analysis" button (POST /start, then navigate to /analysis tab)
- If FAILED → "Retry Analysis" button (same)
- If SCORED → "View Full Score →" and "Approve" / "Reject" buttons

### Documents Section
List of document paths provided, each as a card with a file icon.

**API calls:**
- `GET /applications/{id}` (TanStack Query)
- `GET /applications/{id}/status` (refetch every 3s when status is PROCESSING/AWAITING_HITL)

---

## Page 4 — Analysis Log (`/applications/[id]/analysis`)

**Purpose:** Show the agentic pipeline execution in real time. Shows each node, timing, and status.

### Layout
Full vertical timeline of nodes.

### Progress Bar
Horizontal stepper at the top showing all 8 stages in order:
`Document Detection → Extraction → Validation → Research → Qualitative → Feature Engineering → Risk Scoring → CAM Generation`

Each step: circle indicator (gray = not started, blue animated spinner = active, green check = done, red × = error, amber ⚠ = HITL triggered)

### Node Timeline (below stepper)

For each `StepLog` returned by `GET /applications/{id}/steps`, render a card:
- Left border colored by status (green SUCCESS, red ERROR, amber HITL_TRIGGERED)
- Header row: **node_name** (bold, title-cased e.g. "Document Detection") | status badge | `{execution_time_ms}ms` (right-aligned, monospace)
- Collapsible body (expand on click):
  - "Input" section: JSON pretty-printed in a code block (dark bg, monospace)
  - "Output" section: same
  - If error: error_message in red

### Live Polling
When status is PROCESSING: poll `GET /applications/{id}/status` every 2s to update the progress stepper. Refetch `GET /applications/{id}/steps` every 3s.

### Empty State
If no steps yet and status is INITIALIZED: "Analysis has not started yet." with a Start button.

**API calls:**
- `GET /applications/{id}/steps` (refetch every 3s while PROCESSING)
- `GET /applications/{id}/status` (refetch every 2s while PROCESSING)

---

## Page 5 — Risk Score (`/applications/[id]/score`)

**Purpose:** Detailed risk scoring result and explainability. Core page of the app.

### Only accessible when status is SCORED, UNDER_REVIEW, APPROVED, or REJECTED. Otherwise show "Analysis not complete" placeholder with link to Overview.

### Layout: Three-column row at top, then below sections.

### Top Row — 3 KPI Cards

**Card 1: Composite Score**
- Giant number: e.g. "71.0%" (composite_score × 100, 1 decimal)
- Below: horizontal score bar, full width, gradient from red (0%) to green (100%), filled to score position
- Below bar: "Grade" label in large colored badge (e.g. "AA" in green)

**Card 2: Interest Rate**
- Giant number: e.g. "11.45%" (interest_rate × 100, 2 decimals)
- Label: "Recommended Lending Rate"
- Sub-label: "Base rate + risk premium"

**Card 3: Approved Limit**
- Giant number: ₹-formatted (e.g. "₹ 4.75 Cr")
- Label: "Recommended Limit"
- Sub-label: "Requested: ₹ 5.00 Cr" in gray
- If CCC grade, show "₹ 0 — Application not recommended" in red

### Grade Justification Block
Full-width card with the `grade_justification` string in italic, bordered-left accent line. Below it, the `version_number` and timestamp.

### Feature Breakdown — Horizontal Bar Chart
A Recharts `BarChart` (horizontal) showing all 8 features:
- X axis: 0 to 1 (normalized score)
- Y axis: feature names (human-readable):
  - debt_equity_ratio → "Debt / Equity"
  - interest_coverage_ratio → "Interest Coverage"
  - current_ratio → "Current Ratio"
  - dscr → "DSCR"
  - promoter_holding → "Promoter Holding"
  - revenue_growth_rate → "Revenue Growth"
  - ebitda_margin → "EBITDA Margin"
  - qualitative_adjustment → "Qualitative Signal"
- Each bar colored by its normalized value: < 0.4 = red, 0.4–0.6 = amber, > 0.6 = green
- Tooltip: shows raw value, normalized value, weight, and contribution

### Top Risk Drivers
Section heading: "⚠ Top Risk Drivers"
For each item in `top_risk_drivers` (top 3 worst features):
- Card with left red border
- Feature name (human-readable) + bold
- `interpretation` string below
- Small bar: normalized_value with red fill
- Contribution score: "Contribution: {contribution:.3f} ({weight*100}% weight)"

### Radar Chart
Recharts `RadarChart` showing all 8 normalized feature values. Nice visual for quick profile assessment. Label each axis with the short feature name.

### Approve / Reject Actions
Two full-width buttons at the bottom of the page (only shown if version status is PENDING):
- **Approve** (green, POST `/versions/{active_version_id}/approve`) → confirm dialog first
- **Reject** (red, POST `/versions/{active_version_id}/reject`) → dialog with optional "Reason" textarea

On success: toast notification + refetch application.

**API calls:**
- `GET /applications/{id}/risk`
- `GET /applications/{id}` (to get active_version_id)
- `POST /versions/{version_id}/approve`
- `POST /versions/{version_id}/reject`

---

## Page 6 — Credit Appraisal Memorandum (`/applications/[id]/cam`)

**Purpose:** View the AI-generated CAM narrative.

### Only shown when status is SCORED+. Otherwise: placeholder with link to Overview.

### Layout

**CAM Document Viewer** styled like a formal document / report:
- Header: "CREDIT APPRAISAL MEMORANDUM" centered, bold, large
- Subheader: Company name | PAN | Date generated | Version N
- Horizontal divider

**Section 1: Executive Summary**
Gray rounded card → the `executive_summary` text paragraph.

**Section 2: Key Strengths**
Bulleted list — each item in `key_strengths` as a row with a green ✓ check icon.

**Section 3: Risk Factors**
Bulleted list — each item in `risk_factors` as a row with a red ⚠ warning icon.

**Section 4: Recommendation**
Large card with colored left border (green if contains "Approve", red if "Reject", amber otherwise).
Content: the `recommendation` string, large font.

**Export Button**
Top-right of the page: "Download CAM PDF" button. Opens `cam_file_path` in a new tab (the backend serves it as a static file or you hit the path directly).

**API calls:**
- `GET /applications/{id}/cam`

---

## Page 7 — What-If Simulation (`/applications/[id]/simulate`)

**Purpose:** Officer can tweak financial assumptions and instantly see the impact on score/grade without creating a new version.

### Only accessible when status is SCORED+.

### Layout: Two columns

**Left Column: Input Controls**

Section heading: "Adjust Assumptions"

For each of the 8 features, show a slider + number input row:

| Feature | Display Name | Range | Step |
|---|---|---|---|
| debt_equity_ratio | Debt / Equity Ratio | 0 – 5 | 0.1 |
| interest_coverage_ratio | Interest Coverage Ratio | 0 – 10 | 0.1 |
| current_ratio | Current Ratio | 0 – 5 | 0.1 |
| dscr | DSCR | 0 – 5 | 0.1 |
| promoter_holding | Promoter Holding (%) | 0 – 100 | 1 |
| revenue_growth_rate | Revenue Growth (%) | -50 – 100 | 1 |
| ebitda_margin | EBITDA Margin (%) | -20 – 60 | 1 |
| qualitative_adjustment | Qualitative Signal | -0.1 – 0.1 | 0.01 |

Each row:
- Label (left)
- Slider (middle, full width)
- Number input (right, 80px, synced with slider)
- Show original value below in small gray text ("Original: 1.4")

Pre-fill all sliders with the current feature values from the active risk score.

"Run Simulation" button at bottom of left column — disabled until at least one value is changed.

**Right Column: Results**

Initially shows: "Adjust sliders on the left and click Run Simulation to see results."

After running simulation (`POST /applications/{id}/simulate`):

**Before / After comparison cards (side by side):**
- Left: Baseline — Score: X%, Grade: AAA, Rate: Y%, Limit: ₹Z
- Right: Simulated — Score: X%, Grade: AAA, Rate: Y%, Limit: ₹Z
- Delta row below each: Δ Score: +0.07 (green/red colored), Δ Grade: BBB → A (with arrow), Δ Rate: -0.35%, Δ Limit: +₹50L

**Grade Change Banner:**
If `grade_changed = true`: large amber/green banner "Grade changed from {baseline_grade} to {simulated_grade}"

**Simulation Bar Chart:**
Side-by-side horizontal bars for each feature comparing normalized baseline vs. simulated value.

**"Apply as Control Mode" button:**
If simulation shows an improvement, show this button. Clicking it sends `POST /applications/{id}/chat` with a system-generated message like "Apply simulation: set debt_equity_ratio=1.0, dscr=2.0" which creates a real new version.

Loading state: spinner overlay on right column while POST is in flight.

**API calls:**
- `POST /applications/{id}/simulate` with `{ modifications: { feature: value, ... } }`
- `GET /applications/{id}/risk` (to pre-fill current values)

---

## Page 8 — Officer Chat (`/applications/[id]/chat`)

**Purpose:** Natural language interface. Officer types instructions like "Make the DSCR more conservative" and the AI interprets, re-scores, and creates a new version.

### Only accessible when status is SCORED, UNDER_REVIEW, APPROVED (still allow chat for audit), or REJECTED.

### Layout: Full-height chat interface (like a messaging app)

**Chat window** (scrollable, flex-grow):
- Messages displayed in bubbles:
  - Officer messages: right-aligned, blue bubble, white text
  - System messages: left-aligned, gray bubble, dark text, CredAxis bot avatar (small logo icon)
- Each message shows timestamp below

**History:** Fetch chat history from application data or step logs. There is no dedicated chat history endpoint — reconstruct from `GET /applications/{id}/steps` step logs that contain chat-triggered events, OR just maintain in client state for the session. If the page reloads, messages are lost (acceptable for v1).

**Input area** (fixed at bottom):
- Multi-line textarea (auto-grow up to 5 lines)
- Placeholder: "Type a natural language instruction... e.g. 'Set DSCR assumption to 1.5' or 'What happens if debt/equity improves to 1.0?'"
- Send button (right of textarea), disabled while empty or while loading
- Keyboard shortcut: Cmd/Ctrl+Enter to send

**After sending** (`POST /applications/{id}/chat`):
- Append officer message to chat
- Show typing indicator (three animated dots in a bubble) while waiting for API
- On response: append system message with the `reply` field
- If `new_version_number` is in response, show a special inline "Version v{N} created" event card between messages with the new grade and score
- Toast: "New version v{N} created — Grade: {grade}, Score: {score%}"
- Refetch the application data (grade/score in header may update)

**Request body to API:**
```json
{
  "message": "officers typed message",
  "officer_id": "officer-1"
}
```

**Suggested Quick Actions (above input, shown as chips):**
Pre-built prompt chips that insert text into the field on click:
- "Make the analysis more conservative"
- "What if D/E ratio improves to 1.0?"
- "Recalculate with DSCR of 1.5"
- "Apply stress test — reduce revenue growth by 10%"

**API calls:**
- `POST /applications/{id}/chat`

---

## Page 9 — Version History (`/applications/[id]/versions`)

**Purpose:** Full immutable audit trail of all scoring versions for this application.

### Layout: Timeline

Each version is a card in a vertical list (newest first):

**Version card:**
- Header: "Version {version_number}" (bold) | Status badge (PENDING/APPROVED/REJECTED) | Date
- Grade: colored grade badge (large)
- Score: "{score%}" with mini bar
- Interest Rate: "{X.XX%}"
- Approved Limit: "₹X Cr"
- If `parent_version` is not null: "→ Derived from v{parent_version}" as a small linked chip
- If status = PENDING and this is the active version: "Current Active Version" tag (blue)
- Expand button → reveals:
  - The `modification_summary` JSON (what changed from parent)
  - Key feature values snapshot (if available)

**Version comparison** (optional enhancement): Check two version checkboxes and show a diff table of their feature values and scores.

**Actions per version (only on PENDING versions):**
- "Approve This Version" button
- "Reject This Version" button
(Same calls as on the score page — `POST /versions/{id}/approve` / `reject`)

**API calls:**
- `GET /applications/{id}/versions`

---

## Page 10 — HITL Review (`/applications/[id]/hitl`)

**Purpose:** Analyst provides corrected financial data when the AI pipeline couldn't extract reliable values. This "resumes" the paused application.

### Only visible/accessible when `status === "AWAITING_HITL"`. When status is anything else, show a "No review needed" green card with current status.

### HITL Alert Banner
Full-width amber alert at top:
- Icon: ⚠
- Title: "Human Review Required"
- Body: The `human_reason` string from the status endpoint (e.g. "OCR confidence 0.62 is below threshold 0.75. Manual data entry required." or "Feature validation failed: Missing required feature: dscr")

### Layout: Form

Section heading: "Enter Corrected Financial Data"

Show input fields for all 8 risk features:

| Feature | Display Name | Type | Unit hint |
|---|---|---|---|
| debt_equity_ratio | Debt / Equity Ratio | number | "e.g. 1.4" |
| interest_coverage_ratio | Interest Coverage Ratio | number | "e.g. 2.5" |
| current_ratio | Current Ratio | number | "e.g. 1.6" |
| dscr | Debt Service Coverage Ratio (DSCR) | number | "e.g. 1.3" |
| promoter_holding | Promoter Holding (%) | number | "0 – 100" |
| revenue_growth_rate | Revenue Growth Rate (%) | number | "e.g. 8.5" |
| ebitda_margin | EBITDA Margin (%) | number | "e.g. 14.2" |
| qualitative_adjustment | Qualitative Adjustment | number | "-0.1 to +0.1" |

Required fields (must be filled): `debt_equity_ratio`, `interest_coverage_ratio`, `current_ratio`, `dscr`.
Optional fields: the rest. Show "(optional)" label suffix.

Below features:
- **Analyst Note** — full-width textarea, optional, label "Analyst Note / Justification"
- **Analyst ID** — text input, optional, label "Analyst ID / Name"

**Validation:**
- Required fields must not be empty
- dscr, current_ratio, promoter_holding must be ≥ 0
- promoter_holding must be ≤ 100

**Submit button:**
Full-width, label "Resume Analysis with Corrected Data", green color.
Shows spinner while loading.

**On success:**
- Toast: "Analysis resumed — processing new version..."
- Navigate to `/applications/{id}/analysis`
- The application status will transition back to PROCESSING, then to SCORED

**On error:**
- Toast with red error message (API error detail)

**Request body:**
```json
{
  "corrections": {
    "debt_equity_ratio": 1.8,
    "dscr": 1.3,
    ...
  },
  "analyst_note": "Verified FY23 financials",
  "analyst_id": "analyst-7"
}
```

**API calls:**
- `GET /applications/{id}/status` (to get human_reason, and verify still AWAITING_HITL)
- `POST /applications/{id}/hitl/resume`

---

## Global UI Behaviors

### Toast Notifications (Sonner)
Every mutating action shows a toast:
- Success: green, auto-dismiss 4s
- Error: red, auto-dismiss 6s, shows API `detail` message
- Loading: "Processing..." during long calls

### 409 Conflict Handling
When any API call returns 409: show toast "This application is being modified by another process. Please try again in a moment." — do NOT crash.

### Loading States
Every page section has a skeleton loader while data is fetching. Use `Skeleton` from shadcn.

### Error States
If API returns error: show an `Alert` component with the error message and a "Retry" button.

### Responsive Layout
- Desktop-first (target 1280px+), but functional at 1024px
- Sidebar collapses to icons-only at < 1024px
- Tables scroll horizontally on small screens

### Number Formatting Utilities (`lib/formatters.ts`)
```ts
// Format INR amounts in Indian number system
formatINR(50000000) → "₹ 5,00,00,000" or "₹ 5 Cr" (short form)
formatINR(500000)   → "₹ 5,00,000" or "₹ 5 L"

// Format score as percentage
formatScore(0.71) → "71.0%"

// Format rate as percentage
formatRate(0.1145) → "11.45%"

// Human-readable feature names
featureLabel("debt_equity_ratio") → "Debt / Equity Ratio"
featureLabel("dscr")              → "DSCR"

// Status to human string
statusLabel("AWAITING_HITL") → "Awaiting Review"
statusLabel("INITIALIZED")   → "Initialized"

// Relative time
relativeTime("2024-01-15T10:30:00Z") → "2 days ago"
```

### Grade Color Utility (`lib/colors.ts`)
```ts
gradeColor("AAA") → "#16a34a"
gradeColor("CCC") → "#7f1d1d"

statusColor("PROCESSING") → "#3b82f6"
statusColor("AWAITING_HITL") → "#d97706"
```

---

## Environment Configuration

In `frontend/.env.local` (copy from `frontend/.env.example`):
```
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_APP_NAME=CredAxis
NEXT_PUBLIC_APP_ENV=development
NEXT_PUBLIC_ENABLE_SIMULATION=true
NEXT_PUBLIC_ENABLE_HITL=true
```

---

## Suggested File Structure

```
frontend/
├── app/
│   ├── layout.tsx
│   ├── page.tsx
│   └── applications/
│       ├── page.tsx
│       ├── new/page.tsx
│       └── [id]/
│           ├── layout.tsx
│           ├── page.tsx
│           ├── overview/page.tsx
│           ├── analysis/page.tsx
│           ├── score/page.tsx
│           ├── cam/page.tsx
│           ├── simulate/page.tsx
│           ├── chat/page.tsx
│           ├── versions/page.tsx
│           └── hitl/page.tsx
├── components/
│   ├── ui/                   # shadcn auto-generated
│   ├── layout/
│   │   ├── Sidebar.tsx
│   │   └── AppHeader.tsx
│   ├── applications/
│   │   ├── ApplicationTable.tsx
│   │   ├── ApplicationStatusBadge.tsx
│   │   ├── ApplicationKPIs.tsx
│   │   └── ApplicationForm.tsx
│   ├── score/
│   │   ├── ScoreKPICards.tsx
│   │   ├── FeatureBarChart.tsx
│   │   ├── RadarChart.tsx
│   │   ├── TopRiskDrivers.tsx
│   │   └── ApproveRejectButtons.tsx
│   ├── analysis/
│   │   ├── PipelineStepper.tsx
│   │   └── StepLogCard.tsx
│   ├── simulation/
│   │   ├── FeatureSlider.tsx
│   │   └── SimulationResults.tsx
│   ├── chat/
│   │   ├── ChatWindow.tsx
│   │   ├── ChatMessage.tsx
│   │   └── ChatInput.tsx
│   ├── versions/
│   │   └── VersionCard.tsx
│   └── hitl/
│       └── HITLForm.tsx
├── lib/
│   ├── api.ts
│   ├── formatters.ts
│   ├── colors.ts
│   └── queryClient.ts
├── hooks/
│   ├── useApplication.ts
│   ├── useRiskScore.ts
│   ├── useVersions.ts
│   └── useApplicationStatus.ts    # polling hook
└── types/
    └── index.ts                   # all TS types
```

---

## Key UX Interactions Summary

| User Action | API Call | UI Result |
|---|---|---|
| Create application | POST /applications | Navigate to overview |
| Click "Start Analysis" | POST /applications/{id}/start | Navigate to analysis tab, polling begins |
| Watch pipeline progress | GET /status every 2s | Stepper updates live |
| View score | GET /risk | Full score page renders |
| Approve | POST /versions/{id}/approve | Badge turns green, toast |
| Reject | POST /versions/{id}/reject | Badge turns red, reason saved |
| Type in chat | POST /chat | New version created, chat reply shown |
| Run simulation | POST /simulate | Before/after comparison renders |
| Submit HITL form | POST /hitl/resume | Redirects to analysis, polling restarts |
| View version history | GET /versions | Timeline of all versions |
