# CredAxis — Risk Engine

## Design Principles

1. **Pure functions** — no I/O, no database calls, no LLM calls
2. **Deterministic** — same inputs always produce the same output
3. **Validated inputs** — `validate_features()` rejects bad data before scoring begins
4. **Explainable** — every score comes with per-feature contributions and `top_risk_drivers`
5. **Simulatable** — `simulate_change()` lets officers see the counterfactual impact of assumption changes

---

## Module Map

```
backend/risk_engine/
├── feature_weights.py    # Weight config + sum validation
├── feature_config.py     # Normalizer functions per feature
├── validators.py         # Pre-scoring data quality checks
├── scoring_model.py      # calculate_risk() — main entry point
├── explainability.py     # explain_risk() — adds top_risk_drivers
├── simulation.py         # simulate_change() / simulate_multiple_changes()
└── tests/
    └── test_risk_engine.py
```

---

## Feature Set

| Feature Key | Financial Meaning | Unit |
|---|---|---|
| `debt_equity_ratio` | Total debt / shareholders' equity | ratio |
| `interest_coverage_ratio` | EBIT / interest expense | ratio |
| `current_ratio` | Current assets / current liabilities | ratio |
| `dscr` | Debt Service Coverage Ratio = EBITDA / (principal + interest) | ratio |
| `promoter_holding` | % equity held by promoters | percent (0–100) |
| `revenue_growth_rate` | YoY revenue growth | percent (can be negative) |
| `ebitda_margin` | EBITDA / revenue | percent |
| `qualitative_adjustment` | Composite signal from external research + sentiment | float (-0.1 to +0.1) |

---

## Feature Weights

```python
FEATURE_WEIGHTS = {
    "debt_equity_ratio":      0.20,
    "interest_coverage_ratio": 0.18,
    "current_ratio":           0.12,
    "dscr":                    0.20,
    "promoter_holding":        0.10,
    "revenue_growth_rate":     0.10,
    "ebitda_margin":           0.05,
    "qualitative_adjustment":  0.05,
}
```

Sum = **1.00** (enforced at import time by `validate_weights()`).

---

## Scoring Formula

### Step 1: Normalize Each Feature → [0, 1]

Each feature uses a **tiered bucket normalizer**. Lower normalized value = higher risk.

Example — `debt_equity_ratio`:
| Raw Value | Normalized Score | Interpretation |
|---|---|---|
| ≤ 0.5 | 1.0 | Very healthy leverage |
| 0.5 – 1.0 | 0.85 | Comfortable |
| 1.0 – 1.5 | 0.65 | Moderate leverage |
| 1.5 – 2.0 | 0.45 | Elevated risk |
| 2.0 – 3.0 | 0.25 | High leverage |
| > 3.0 | 0.0 | Distress zone |

### Step 2: Weighted Sum

$$\text{composite\_score} = \sum_{i} w_i \times n_i$$

where $w_i$ is the weight and $n_i$ is the normalized value for feature $i$.

Result is in $[0, 1]$. Higher composite score = lower risk = better credit.

### Step 3: Grade Assignment

| Composite Score | Grade | Risk Level |
|---|---|---|
| ≥ 0.80 | AAA | Minimal |
| ≥ 0.70 | AA | Low |
| ≥ 0.60 | A | Low-Moderate |
| ≥ 0.50 | BBB | Moderate |
| ≥ 0.40 | BB | Moderate-High |
| ≥ 0.30 | B | High |
| < 0.30 | CCC | Speculative / Distress |

### Step 4: Interest Rate

$$\text{interest\_rate} = \text{BASE\_RATE} + (1 - \text{composite\_score}) \times \text{RISK\_PREMIUM\_MULTIPLIER}$$

At defaults (`BASE_RATE=0.10`, `MULTIPLIER=0.05`):
- AAA borrower (score 0.85) → **10% + 0.75% = 10.75%**
- CCC borrower (score 0.20) → **10% + 4.0% = 14.0%**

### Step 5: Approved Limit

Applied as a fraction of `requested_loan_amount`:

| Grade | Multiplier |
|---|---|
| AAA | 1.00 (100% of request) |
| AA | 0.95 |
| A | 0.90 |
| BBB | 0.80 |
| BB | 0.65 |
| B | 0.50 |
| CCC | 0.00 (reject) |

---

## `calculate_risk()` — Return Schema

```python
{
    "composite_score": float,       # 0–1
    "grade": str,                   # "AAA" .. "CCC"
    "interest_rate": float,         # e.g. 0.1175 (11.75%)
    "approved_limit": float,        # INR
    "requested_limit": float,       # INR
    "feature_contributions": {
        "debt_equity_ratio": float, # normalized * weight
        ...
    },
    "feature_normalized_values": {
        "debt_equity_ratio": float, # 0–1 normalized
        ...
    }
}
```

---

## Explainability — `explain_risk()`

Wraps `calculate_risk()` and appends:

```python
{
    # ... all fields from calculate_risk()
    "top_risk_drivers": [
        {
            "feature": "debt_equity_ratio",
            "normalized_value": 0.25,
            "weight": 0.20,
            "contribution": 0.05,
            "interpretation": "High leverage detected (D/E=2.4)"
        },
        ...  # top 3 worst contributors
    ],
    "grade_justification": "Grade BB assigned. Score 0.46 reflects elevated risk driven by high leverage and weak DSCR."
}
```

Top risk drivers are sorted by `contribution` ascending (worst first). This output powers the frontend's "Why This Score?" panel.

---

## Input Validation — `validate_features()`

Called before scoring. Raises `ValueError` with a descriptive message on any of:

| Check | Condition | Example Error |
|---|---|---|
| Missing required | Feature not in dict | `"Missing required feature: dscr"` |
| None value | Feature is `None` | `"debt_equity_ratio is None"` |
| NaN / Inf | Invalid float | `"interest_coverage_ratio is NaN"` |
| Negativity check | Feature that must be ≥ 0 is negative | `"promoter_holding must be non-negative"` |
| Bounds check | Feature out of expected range | `"ebitda_margin out of bounds [-50, 100]"` |

---

## Simulation — `simulate_change()`

```python
result = simulate_change(
    features=current_features,
    feature_name="debt_equity_ratio",
    new_value=1.2
)

# Returns:
{
    "baseline_score": 0.54,
    "simulated_score": 0.61,
    "delta_score": +0.07,
    "baseline_grade": "BBB",
    "simulated_grade": "A",
    "grade_changed": True,
    "delta_interest_rate": -0.0035,
    "delta_approved_limit": 5000000.0
}
```

`simulate_multiple_changes(features, modifications)` runs a batch of simulations, returning one result dict per feature change. Used by the frontend's "What-If" panel.

---

## Test Coverage (`test_risk_engine.py`)

| Test | Scenario |
|---|---|
| `test_weight_sum_is_one` | Validates `FEATURE_WEIGHTS` sums to 1.0 |
| `test_low_risk_scenario` | Healthy company → grade AAA/AA |
| `test_high_risk_scenario` | Distressed company → grade BB/B/CCC |
| `test_litigation_flag_impact` | High litigation count → lower qualitative |
| `test_gst_bank_mismatch` | Mismatch flag → qualitative penalty |
| `test_control_mode_recalculation` | Override one feature → score changes deterministically |
| `test_missing_feature_raises` | `validate_features()` raises on missing key |
| `test_none_feature_raises` | `validate_features()` raises on None |
| `test_negative_feature_raises` | `validate_features()` raises on negative forbidden field |
| `test_score_is_deterministic` | Same input → identical output across 100 runs |
| `test_output_structure` | All required keys present in `calculate_risk()` output |
| `test_simulation_delta` | `simulate_change()` produces non-zero delta |
| `test_ccc_grade_zero_limit` | CCC grade → approved_limit = 0 |
