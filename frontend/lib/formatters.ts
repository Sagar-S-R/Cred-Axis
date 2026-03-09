import { formatDistanceToNow } from "date-fns";

// ─── INR Formatting ───────────────────────────────────────────────────────────

export function formatINR(amount: number | undefined | null, short = false): string {
    if (!amount || amount < 0) return "—";
    if (short) {
        if (amount >= 10000000) return `₹${(amount / 10000000).toFixed(2)} Cr`;
        if (amount >= 100000) return `₹${(amount / 100000).toFixed(2)} L`;
        if (amount >= 1000) return `₹${(amount / 1000).toFixed(1)}K`;
        return `₹${amount.toLocaleString("en-IN")}`;
    }
    return new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        minimumFractionDigits: 0,
        maximumFractionDigits: 0,
    }).format(amount);
}

export function formatINRWords(amount: number): string {
    if (amount >= 10000000) {
        const crore = amount / 10000000;
        return `${crore % 1 === 0 ? crore : crore.toFixed(2)} Crore Rupees`;
    }
    if (amount >= 100000) {
        const lakh = amount / 100000;
        return `${lakh % 1 === 0 ? lakh : lakh.toFixed(2)} Lakh Rupees`;
    }
    if (amount >= 1000) {
        const thousand = amount / 1000;
        return `${thousand % 1 === 0 ? thousand : thousand.toFixed(1)} Thousand Rupees`;
    }
    return `${amount} Rupees`;
}

// ─── Score & Rate ─────────────────────────────────────────────────────────────

export function formatScore(score: number): string {
    return `${(score * 100).toFixed(1)}%`;
}

export function formatRate(rate: number): string {
    return `${(rate * 100).toFixed(2)}%`;
}

export function formatScoreNumber(score: number): number {
    return Math.round(score * 100 * 10) / 10;
}

// ─── Feature Labels ───────────────────────────────────────────────────────────

const FEATURE_LABELS: Record<string, string> = {
    debt_equity_ratio: "Debt / Equity Ratio",
    interest_coverage_ratio: "Interest Coverage Ratio",
    current_ratio: "Current Ratio",
    dscr: "DSCR",
    promoter_holding: "Promoter Holding",
    revenue_growth_rate: "Revenue Growth Rate",
    ebitda_margin: "EBITDA Margin",
    qualitative_adjustment: "Qualitative Signal",
};

const FEATURE_LABELS_SHORT: Record<string, string> = {
    debt_equity_ratio: "D/E Ratio",
    interest_coverage_ratio: "Int. Coverage",
    current_ratio: "Current Ratio",
    dscr: "DSCR",
    promoter_holding: "Promoter Hold.",
    revenue_growth_rate: "Rev. Growth",
    ebitda_margin: "EBITDA Margin",
    qualitative_adjustment: "Qualitative",
};

export function featureLabel(key: string): string {
    return FEATURE_LABELS[key] ?? key.replace(/_/g, " ");
}

export function featureLabelShort(key: string): string {
    return FEATURE_LABELS_SHORT[key] ?? key.replace(/_/g, " ");
}

// ─── Status Labels ────────────────────────────────────────────────────────────

const STATUS_LABELS: Record<string, string> = {
    INITIALIZED: "Initialized",
    PROCESSING: "Processing",
    AWAITING_HITL: "Awaiting Review",
    SCORED: "Scored",
    UNDER_REVIEW: "Under Review",
    APPROVED: "Approved",
    REJECTED: "Rejected",
    FAILED: "Failed",
};

export function statusLabel(status: string): string {
    return STATUS_LABELS[status] ?? status;
}

// ─── Stage Labels ─────────────────────────────────────────────────────────────

const STAGE_LABELS: Record<string, string> = {
    DOCUMENT_DETECTION: "Document Detection",
    EXTRACTION: "Extraction",
    VALIDATION: "Validation",
    RESEARCH: "Research",
    QUALITATIVE: "Qualitative",
    FEATURE_ENGINEERING: "Feature Engineering",
    RISK_SCORING: "Risk Scoring",
    CAM_GENERATION: "CAM Generation",
};

export function stageLabel(stage: string): string {
    return STAGE_LABELS[stage] ?? stage;
}

// ─── Time Formatting ──────────────────────────────────────────────────────────

export function relativeTime(dateStr: string): string {
    try {
        return formatDistanceToNow(new Date(dateStr), { addSuffix: true });
    } catch {
        return dateStr;
    }
}

export function formatDate(dateStr: string): string {
    try {
        return new Date(dateStr).toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric",
        });
    } catch {
        return dateStr;
    }
}

export function formatDateTime(dateStr: string): string {
    try {
        return new Date(dateStr).toLocaleString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit",
        });
    } catch {
        return dateStr;
    }
}

// ─── Node Name Formatting ─────────────────────────────────────────────────────

export function formatNodeName(nodeName: string): string {
    return nodeName
        .toLowerCase()
        .replace(/_/g, " ")
        .replace(/\b\w/g, (c) => c.toUpperCase());
}
