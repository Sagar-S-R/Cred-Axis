# CredAxis — Feature Definitions

## Overview

The risk engine uses **8 financial and qualitative features** to compute the composite credit score. This document defines each feature: what it measures, how it is calculated, how it is normalized, and how to interpret its risk signal.

---

## 1. `debt_equity_ratio`

**Category:** Leverage

**Definition:** Total financial debt divided by shareholders' equity.

$$\text{D/E} = \frac{\text{Total Debt}}{\text{Total Equity}}$$

**Extracted from:** Balance sheet (financial statements)

**Risk interpretation:**
- A rising D/E indicates the company is increasingly financed by debt, raising default risk.
- In Indian corporate lending, D/E > 2.0 is typically considered high risk.
- Negative equity (negative D/E) is a critical red flag (in distress).

**Normalizer (tiered):**

| Raw Value | Normalized | Risk Level |
|---|---|---|
| ≤ 0.5 | 1.00 | Minimal |
| 0.5 – 1.0 | 0.85 | Low |
| 1.0 – 1.5 | 0.65 | Low-Moderate |
| 1.5 – 2.0 | 0.45 | Moderate-High |
| 2.0 – 3.0 | 0.25 | High |
| > 3.0 | 0.00 | Distress |

**Weight:** 0.20 (highest — most predictive of default)

---

## 2. `interest_coverage_ratio`

**Category:** Debt Service Capacity

**Definition:** Earnings Before Interest and Taxes (EBIT) divided by interest expense.

$$\text{ICR} = \frac{\text{EBIT}}{\text{Interest Expense}}$$

**Extracted from:** Income statement

**Risk interpretation:**
- ICR < 1.0 means the company cannot cover interest payments from operations — immediate distress.
- ICR = 2.0 is generally the floor for investment-grade corporate lending.
- ICR > 4.0 indicates high capacity with ample headroom.

**Normalizer:**

| Raw Value | Normalized | Risk Level |
|---|---|---|
| < 1.0 | 0.00 | Cannot service debt |
| 1.0 – 1.5 | 0.20 | Marginal |
| 1.5 – 2.0 | 0.45 | Adequate |
| 2.0 – 3.0 | 0.65 | Comfortable |
| 3.0 – 5.0 | 0.85 | Strong |
| > 5.0 | 1.00 | Excellent |

**Weight:** 0.18

---

## 3. `current_ratio`

**Category:** Liquidity

**Definition:** Current assets divided by current liabilities.

$$\text{Current Ratio} = \frac{\text{Current Assets}}{\text{Current Liabilities}}$$

**Extracted from:** Balance sheet

**Risk interpretation:**
- Current ratio < 1.0 means the company has more short-term obligations than liquid assets — liquidity crisis risk.
- The healthy range for Indian manufacturing/services is 1.2–2.5.
- Very high current ratio (> 4.0) may indicate idle assets (opportunity cost, not a risk signal).

**Normalizer:**

| Raw Value | Normalized | Risk Level |
|---|---|---|
| < 0.8 | 0.00 | Liquidity crisis |
| 0.8 – 1.0 | 0.20 | Stressed |
| 1.0 – 1.2 | 0.50 | Marginal |
| 1.2 – 2.0 | 0.85 | Healthy |
| 2.0 – 3.5 | 1.00 | Strong |
| > 3.5 | 0.90 | Slight excess (minor penalty) |

**Weight:** 0.12

---

## 4. `dscr`

**Category:** Debt Service Capacity

**Definition:** Debt Service Coverage Ratio — EBITDA divided by total debt service (principal repayments + interest).

$$\text{DSCR} = \frac{\text{EBITDA}}{\text{Principal Repayments} + \text{Interest Expense}}$$

**Extracted from:** Income statement + loan schedule

**Risk interpretation:**
- DSCR < 1.0 means cash flow is insufficient to meet debt repayment obligations.
- DSCR = 1.0 is break-even; in practice lenders require ≥ 1.25 as a covenant.
- DSCR > 2.0 provides strong coverage against revenue downturns.
- Used as the primary cash-flow-based lending criterion by most banks.

**Normalizer:**

| Raw Value | Normalized | Risk Level |
|---|---|---|
| < 1.0 | 0.00 | Cash flow insufficient |
| 1.0 – 1.25 | 0.25 | Below covenant threshold |
| 1.25 – 1.5 | 0.55 | At minimum threshold |
| 1.5 – 2.0 | 0.75 | Adequate |
| 2.0 – 2.5 | 0.90 | Strong |
| > 2.5 | 1.00 | Excellent |

**Weight:** 0.20 (tied highest — most direct measure of repayment ability)

---

## 5. `promoter_holding`

**Category:** Governance / Alignment

**Definition:** Percentage of company equity held by promoters (founders/controlling shareholders).

$$\text{Promoter Holding} = \frac{\text{Promoter Shares}}{\text{Total Shares}} \times 100$$

**Extracted from:** MCA/SEBI filings, annual report

**Risk interpretation:**
- High promoter holding signals skin-in-the-game and alignment with lender interests.
- Low promoter holding (< 30%) in an unlisted company raises governance concerns.
- Very high holding (> 75%) in a listed company may indicate low float and governance risk (different context).
- For unlisted corporate lending, > 50% is generally positive.

**Normalizer (for unlisted corporate context):**

| Raw Value | Normalized | Risk Level |
|---|---|---|
| < 20% | 0.10 | Very low skin-in-game |
| 20–35% | 0.35 | Concern |
| 35–50% | 0.60 | Acceptable |
| 50–70% | 0.85 | Strong alignment |
| > 70% | 1.00 | Maximum alignment |

**Weight:** 0.10

---

## 6. `revenue_growth_rate`

**Category:** Business Momentum

**Definition:** Year-over-year percentage change in revenue.

$$\text{Revenue Growth} = \frac{\text{Revenue}_{t} - \text{Revenue}_{t-1}}{\text{Revenue}_{t-1}} \times 100$$

**Extracted from:** Income statement (two consecutive years)

**Risk interpretation:**
- Declining revenue (negative growth) is a leading indicator of future default risk.
- Growth > 15% signals strong business momentum.
- Very high growth (> 50%) can inflate risk expectations and may mask margin compression.

**Normalizer:**

| Raw Value | Normalized | Risk Level |
|---|---|---|
| < -10% | 0.00 | Revenue in sharp decline |
| -10% – 0% | 0.20 | Declining |
| 0% – 5% | 0.45 | Stagnant |
| 5% – 15% | 0.70 | Moderate growth |
| 15% – 30% | 0.90 | Strong growth |
| > 30% | 1.00 | High growth |

**Weight:** 0.10

---

## 7. `ebitda_margin`

**Category:** Profitability

**Definition:** EBITDA as a percentage of revenue.

$$\text{EBITDA Margin} = \frac{\text{EBITDA}}{\text{Revenue}} \times 100$$

**Extracted from:** Income statement

**Risk interpretation:**
- EBITDA margin measures operational efficiency before financing and non-cash costs.
- < 5% indicates thin margins with little buffer for cost shocks.
- 15–25% is the healthy range for most Indian mid-market sectors.
- > 35% indicates premium pricing power or high economies of scale.

**Normalizer:**

| Raw Value | Normalized | Risk Level |
|---|---|---|
| < 0% | 0.00 | Operating at a loss |
| 0% – 5% | 0.20 | Very thin margins |
| 5% – 10% | 0.45 | Marginal |
| 10% – 20% | 0.70 | Healthy |
| 20% – 30% | 0.90 | Strong |
| > 30% | 1.00 | Excellent |

**Weight:** 0.05

---

## 8. `qualitative_adjustment`

**Category:** Qualitative / External Signal

**Definition:** A composite signal in $[-0.1, +0.1]$ derived from:
- Promoter background and track record
- Regulatory risk (RBI, GST, MCA compliance)
- Negative news flags
- GST–bank statement revenue mismatch
- Litigation count
- Industry outlook

**Calculated by:** The `qualitative` node using keyword analysis of `external_intel` + the `research` node's structured output.

**Risk interpretation:**
- Positive value (+0.05 to +0.10) → favorable external signals; slight upward score nudge.
- Negative value (-0.10 to -0.05) → unfavorable signals; downward score nudge.
- Acts as a soft signal to account for risks not captured in financial ratios alone.

**Examples:**
| Signal | Adjustment |
|---|---|
| Litigation count > 5 | -0.06 |
| GST–bank mismatch > 20% | -0.08 |
| Negative news flag = True | -0.05 |
| Regulatory risk score > 0.7 | -0.04 |
| Promoter risk score < 0.3 | +0.05 |
| Positive industry outlook | +0.03 |

**Normalizer:** Linear mapping from $[-0.1, +0.1]$ → $[0, 1]$:
$$\text{normalized} = \frac{\text{value} + 0.1}{0.2}$$

**Weight:** 0.05

---

## Feature Completeness Requirements

| Feature | Required? | Default if Missing |
|---|---|---|
| `debt_equity_ratio` | **Yes** | No default — triggers HITL |
| `interest_coverage_ratio` | **Yes** | No default — triggers HITL |
| `current_ratio` | **Yes** | No default — triggers HITL |
| `dscr` | **Yes** | No default — triggers HITL |
| `promoter_holding` | No | 50.0 (neutral) |
| `revenue_growth_rate` | No | 5.0 (flat growth) |
| `ebitda_margin` | No | 10.0 (lean healthy) |
| `qualitative_adjustment` | No | 0.0 (neutral) |

If any **required** feature is missing after extraction and validation, `feature_engineering_node` sets `requires_human = True` and the pipeline pauses for HITL.
