"""
PDF Report Generation Service.

Generates a Credit Assessment Report for the latest version of an application.
Uses PyMuPDF (fitz) which is already in requirements.txt.
"""
from __future__ import annotations

import io
from typing import Any

import fitz  # PyMuPDF

# ── Colour palette (RGB 0-1) ──────────────────────────────────────────────────
C_DARK   = (0.172, 0.094, 0.063)   # #2c1810
C_MED    = (0.361, 0.200, 0.090)   # #5c3317
C_ACCENT = (0.627, 0.384, 0.165)   # #a0622a
C_MUTED  = (0.545, 0.435, 0.369)   # #8b6f5e
C_BORDER = (0.929, 0.878, 0.800)   # #ede0cc
C_BG     = (0.929, 0.878, 0.800)   # card fill
C_GREEN  = (0.290, 0.490, 0.349)   # strengths
C_RED    = (0.769, 0.451, 0.165)   # risks / amber
C_WHITE  = (1.0,   1.0,   1.0)
C_BLACK  = (0.0,   0.0,   0.0)

PAGE_W   = 595
PAGE_H   = 842
MARGIN   = 48
CONTENT  = PAGE_W - 2 * MARGIN   # 499


def _rgb(hex_color: str):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i+2], 16) / 255 for i in (0, 2, 4))


def _format_inr(amount: float | None) -> str:
    if amount is None:
        return "N/A"
    crore = amount / 1e7
    if crore >= 1:
        return f"₹{crore:.2f} Cr"
    lakh = amount / 1e5
    return f"₹{lakh:.2f} L"


async def generate_pdf_report(
    application,
    version,
) -> bytes:
    """
    Build a PDF Credit Assessment Report and return raw bytes.

    Parameters
    ----------
    application : Application ORM instance (or dict-compatible)
    version     : DecisionVersion ORM instance (or dict-compatible)
    """
    doc = fitz.open()
    ctx = _RenderContext(doc)
    ctx.new_page()

    # ── Header band ───────────────────────────────────────────────────────────
    ctx.filled_rect(0, 0, PAGE_W, 80, C_DARK)
    ctx.text("CredAxis", 48, 22, size=20, color=C_WHITE, bold=True)
    ctx.text("Credit Assessment Report", 48, 44, size=10, color=(0.8, 0.7, 0.6))

    # company name right-aligned in header
    company = getattr(application, "company_name", "—")
    ctx.text(company, PAGE_W - MARGIN, 28, size=13, color=C_WHITE, bold=True, align="right")
    pan = getattr(application, "pan_number", None) or ""
    if pan:
        ctx.text(pan, PAGE_W - MARGIN, 46, size=9, color=(0.75, 0.65, 0.55), align="right")

    ctx.y = 100

    # ── Version info bar ─────────────────────────────────────────────────────
    vn = getattr(version, "version_number", 1)
    status = str(getattr(version, "status", "PENDING")).upper()
    status_color = C_GREEN if status == "APPROVED" else (C_RED if status == "REJECTED" else C_MUTED)
    ctx.text(f"Assessment Version {vn}  ·  Status: {status}", MARGIN, ctx.y, size=9, color=status_color)
    ctx.y += 20

    ctx.hline()

    # ── 4 metric tiles ────────────────────────────────────────────────────────
    ctx.y += 8
    risk_score     = getattr(version, "risk_score", None)
    risk_grade     = getattr(version, "risk_grade", None) or "—"
    interest_rate  = getattr(version, "interest_rate", None)
    approved_limit = getattr(version, "approved_limit", None)

    metrics = [
        ("RISK SCORE",     f"{risk_score * 100:.1f}%" if risk_score is not None else "—"),
        ("GRADE",          risk_grade),
        ("INTEREST RATE",  f"{interest_rate:.2f}%" if interest_rate is not None else "—"),
        ("APPROVED LIMIT", _format_inr(approved_limit)),
    ]
    tile_w = CONTENT / 4 - 6
    tx = MARGIN
    for label, value in metrics:
        ctx.filled_rect(tx, ctx.y, tx + tile_w, ctx.y + 46, C_BG, radius=4)
        ctx.text(label, tx + 8, ctx.y + 10, size=7, color=C_MUTED)
        ctx.text(value, tx + 8, ctx.y + 24, size=13, color=C_DARK, bold=True)
        tx += tile_w + 8
    ctx.y += 58

    # ── Scoring Metrics table ─────────────────────────────────────────────────
    feature_snapshot: dict[str, Any] = {}
    if hasattr(version, "feature_snapshot") and version.feature_snapshot:
        feature_snapshot = dict(version.feature_snapshot)

    full_risk: dict[str, Any] = {}
    if hasattr(version, "full_risk_output") and version.full_risk_output:
        full_risk = dict(version.full_risk_output)

    if feature_snapshot:
        ctx.section_heading("SCORING METRICS")
        col_w = CONTENT / 2 - 4
        entries = list(feature_snapshot.items())
        for i in range(0, len(entries), 2):
            row_y = ctx.y
            for j, (key, val) in enumerate(entries[i:i+2]):
                cx = MARGIN + j * (col_w + 8)
                label = _human_label(key)
                val_str = f"{float(val):.4f}" if isinstance(val, (int, float)) else str(val)
                ctx.filled_rect(cx, row_y, cx + col_w, row_y + 18, (0.96, 0.93, 0.89), radius=2)
                ctx.text(label, cx + 6, row_y + 5, size=7.5, color=C_MED)
                ctx.text(val_str, cx + col_w - 6, row_y + 5, size=7.5, color=C_DARK, bold=True, align="right", max_x=cx + col_w - 6)
            ctx.y += 22
        ctx.y += 4

    # ── CAM ───────────────────────────────────────────────────────────────────
    cam: dict[str, Any] = full_risk.get("cam_summary") or {}
    if cam:
        exec_summary = cam.get("executive_summary", "")
        strengths    = cam.get("credit_strengths") or []
        risks        = cam.get("credit_risks") or []
        rec          = cam.get("recommendation", "")
        covenants    = cam.get("key_covenants") or []
        triggers     = cam.get("monitoring_triggers") or []

        ctx.section_heading("CREDIT APPRAISAL MEMO")

        if rec:
            rec_color = C_GREEN if rec == "APPROVE" else (C_RED if rec == "REJECT" else C_ACCENT)
            ctx.text(f"Recommendation: {rec.replace('_', ' ')}", MARGIN, ctx.y, size=9, color=rec_color, bold=True)
            ctx.y += 14

        if exec_summary:
            ctx.wrapped_text(exec_summary, MARGIN, ctx.y, CONTENT, size=8.5, color=C_DARK)
            ctx.y += 10

        if strengths or risks:
            half = CONTENT / 2 - 4
            sy = ry = ctx.y
            if strengths:
                ctx.text("Credit Strengths", MARGIN, sy, size=8, color=C_GREEN, bold=True)
                sy += 12
                for s in strengths:
                    sy = ctx.wrapped_text(f"• {s}", MARGIN, sy, half - 4, size=7.5, color=C_DARK)
                    sy += 4
            if risks:
                ctx.text("Credit Risks", MARGIN + half + 8, ry, size=8, color=C_RED, bold=True)
                ry += 12
                for r in risks:
                    ry = ctx.wrapped_text(f"• {r}", MARGIN + half + 8, ry, half - 4, size=7.5, color=C_DARK)
                    ry += 4
            ctx.y = max(sy, ry) + 6

        if covenants:
            ctx.text("Proposed Covenants", MARGIN, ctx.y, size=8, color=C_MED, bold=True)
            ctx.y += 10
            for c in covenants:
                ctx.text(f"– {c}", MARGIN + 8, ctx.y, size=7.5, color=C_DARK)
                ctx.y += 12

        if triggers:
            ctx.y += 4
            ctx.text("Early Warning Triggers", MARGIN, ctx.y, size=8, color=C_ACCENT, bold=True)
            ctx.y += 10
            for t in triggers:
                ctx.text(f"⚑ {t}", MARGIN + 8, ctx.y, size=7.5, color=C_DARK)
                ctx.y += 12

    # ── External Intel ────────────────────────────────────────────────────────
    intel: dict[str, Any] = full_risk.get("external_intel") or {}
    if intel:
        summary = intel.get("summary") or intel.get("research_notes") or ""
        news_flag = intel.get("negative_news_flag")
        news_items = intel.get("negative_news_items") or []

        ctx.section_heading("MARKET INTELLIGENCE")
        if summary:
            ctx.wrapped_text(summary, MARGIN, ctx.y, CONTENT, size=8.5, color=C_DARK)
            ctx.y += 10

        if news_flag is not None:
            flag_label = "⚠ Negative News Detected" if news_flag else "✓ No Adverse News Found"
            flag_color = C_RED if news_flag else C_GREEN
            ctx.text(flag_label, MARGIN, ctx.y, size=8, color=flag_color, bold=True)
            ctx.y += 12

        for item in news_items:
            ctx.text(f"• {item}", MARGIN + 8, ctx.y, size=7.5, color=C_DARK)
            ctx.y += 11

    # ── Footer ────────────────────────────────────────────────────────────────
    for page in doc:
        page.draw_line(
            fitz.Point(MARGIN, PAGE_H - 32),
            fitz.Point(PAGE_W - MARGIN, PAGE_H - 32),
            color=C_BORDER, width=0.5,
        )
        page.insert_text(
            fitz.Point(MARGIN, PAGE_H - 20),
            "CredAxis · Confidential · Generated for internal credit officer use only",
            fontsize=7, color=C_MUTED,
        )
        pno = page.number + 1
        page.insert_text(
            fitz.Point(PAGE_W - MARGIN - 30, PAGE_H - 20),
            f"Page {pno}",
            fontsize=7, color=C_MUTED,
        )

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


# ── Internal rendering context ────────────────────────────────────────────────

class _RenderContext:
    SAFE_BOTTOM = PAGE_H - 50

    def __init__(self, doc: fitz.Document):
        self.doc = doc
        self.page: fitz.Page = None  # type: ignore
        self.y: float = 0

    def new_page(self):
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        self.y = 100

    def _ensure_space(self, needed: float = 30):
        if self.y + needed > self.SAFE_BOTTOM:
            self.new_page()

    def filled_rect(self, x0, y0, x1, y1, color, radius=0):
        rect = fitz.Rect(x0, y0, x1, y1)
        self.page.draw_rect(rect, color=None, fill=color, width=0)

    def hline(self, color=C_BORDER):
        self._ensure_space(10)
        self.page.draw_line(
            fitz.Point(MARGIN, self.y),
            fitz.Point(PAGE_W - MARGIN, self.y),
            color=color, width=0.5,
        )
        self.y += 8

    def text(self, s: str, x: float, y: float, size=9, color=C_DARK, bold=False,
             align="left", max_x: float | None = None):
        self._ensure_space(size + 4)
        fontname = "hebo" if bold else "helv"
        if align == "right":
            ref_x = max_x if max_x is not None else x
            tw = fitz.get_text_length(s, fontname=fontname, fontsize=size)
            x = ref_x - tw
        self.page.insert_text(
            fitz.Point(x, y + size),
            s,
            fontname=fontname,
            fontsize=size,
            color=color,
        )

    def wrapped_text(self, s: str, x: float, y: float, width: float,
                     size=9, color=C_DARK) -> float:
        """Insert text wrapping within `width`. Returns new y after text."""
        self._ensure_space(size + 4)
        rect = fitz.Rect(x, y, x + width, y + 500)
        rc = self.page.insert_textbox(
            rect, s,
            fontname="helv", fontsize=size, color=color,
            align=fitz.TEXT_ALIGN_LEFT,
        )
        # rc is leftover height (negative means overflow, not used here)
        line_h = size * 1.4
        lines = max(1, (len(s) * size * 0.5) // width + 1)
        new_y = y + lines * line_h + 2
        self.y = new_y
        return new_y

    def section_heading(self, title: str):
        self._ensure_space(28)
        self.y += 8
        self.filled_rect(MARGIN, self.y, PAGE_W - MARGIN, self.y + 18, (0.90, 0.84, 0.76))
        self.text(title, MARGIN + 6, self.y + 2, size=8, color=C_DARK, bold=True)
        self.y += 26


# ── Feature label map (mirrors frontend formatters) ───────────────────────────

_FEATURE_LABELS: dict[str, str] = {
    "debt_to_equity": "Debt / Equity Ratio",
    "interest_coverage_ratio": "Interest Coverage Ratio",
    "capacity_utilization": "Capacity Utilization",
    "revenue_volatility": "Revenue Volatility",
    "cash_flow_volatility": "Cash Flow Volatility",
    "gst_bank_mismatch_percent": "GST Bank Mismatch %",
    "promoter_risk_score": "Promoter Risk Score",
    "regulatory_risk_score": "Regulatory Risk Score",
    "litigation_count": "Litigation Count",
    "negative_news_flag": "Negative News Flag",
    "search_confidence": "Search Confidence",
}


def _human_label(key: str) -> str:
    if key in _FEATURE_LABELS:
        return _FEATURE_LABELS[key]
    return key.replace("_", " ").title()
