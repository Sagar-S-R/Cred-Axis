// ─── Grade Colors ─────────────────────────────────────────────────────────────

export function gradeColor(grade: string): string {
    const colors: Record<string, string> = {
        AAA: "#16a34a",
        AA: "#22c55e",
        A: "#84cc16",
        BBB: "#eab308",
        BB: "#f97316",
        B: "#ef4444",
        CCC: "#7f1d1d",
        LOW: "#16a34a",
        MEDIUM: "#d97706",
        HIGH: "#dc2626",
    };
    return colors[grade] ?? "#64748b";
}

export function gradeBg(grade: string): string {
    const colors: Record<string, string> = {
        AAA: "#dcfce7",
        AA: "#f0fdf4",
        A: "#f7fee7",
        BBB: "#fefce8",
        BB: "#fff7ed",
        B: "#fef2f2",
        CCC: "#fdf2f8",
        LOW: "#dcfce7",
        MEDIUM: "#fef3c7",
        HIGH: "#fee2e2",
    };
    return colors[grade] ?? "#f1f5f9";
}

export function gradeTextColor(grade: string): string {
    const colors: Record<string, string> = {
        AAA: "#15803d",
        AA: "#16a34a",
        A: "#65a30d",
        BBB: "#a16207",
        BB: "#c2410c",
        B: "#dc2626",
        CCC: "#7f1d1d",
        LOW: "#15803d",
        MEDIUM: "#92400e",
        HIGH: "#dc2626",
    };
    return colors[grade] ?? "#374151";
}

// ─── Status Colors ────────────────────────────────────────────────────────────

export function statusColor(status: string): string {
    const colors: Record<string, string> = {
        INITIALIZED: "#94a3b8",
        PROCESSING: "#3b82f6",
        AWAITING_HITL: "#d97706",
        SCORED: "#4f46e5",
        UNDER_REVIEW: "#9333ea",
        APPROVED: "#16a34a",
        REJECTED: "#dc2626",
        FAILED: "#be123c",
    };
    return colors[status] ?? "#64748b";
}

export function statusBg(status: string): string {
    const colors: Record<string, string> = {
        INITIALIZED: "#f1f5f9",
        PROCESSING: "#dbeafe",
        AWAITING_HITL: "#fef3c7",
        SCORED: "#e0e7ff",
        UNDER_REVIEW: "#f3e8ff",
        APPROVED: "#dcfce7",
        REJECTED: "#fee2e2",
        FAILED: "#fff1f2",
    };
    return colors[status] ?? "#f8fafc";
}

export function statusTextColor(status: string): string {
    const colors: Record<string, string> = {
        INITIALIZED: "#64748b",
        PROCESSING: "#1d4ed8",
        AWAITING_HITL: "#d97706",
        SCORED: "#4338ca",
        UNDER_REVIEW: "#7c3aed",
        APPROVED: "#15803d",
        REJECTED: "#dc2626",
        FAILED: "#be123c",
    };
    return colors[status] ?? "#374151";
}

export function statusBorder(status: string): string {
    const colors: Record<string, string> = {
        INITIALIZED: "#e2e8f0",
        PROCESSING: "#bfdbfe",
        AWAITING_HITL: "#fde68a",
        SCORED: "#c7d2fe",
        UNDER_REVIEW: "#e9d5ff",
        APPROVED: "#bbf7d0",
        REJECTED: "#fecaca",
        FAILED: "#fecdd3",
    };
    return colors[status] ?? "#e2e8f0";
}

// ─── Normalized Value Colors ──────────────────────────────────────────────────
// For feature bar chart cell coloring
export function normalizedValueColor(value: number): string {
    if (value >= 0.6) return "#16a34a";
    if (value >= 0.4) return "#d97706";
    return "#dc2626";
}

// ─── Score Bar Gradient ───────────────────────────────────────────────────────
export function scoreBarColor(score: number): string {
    if (score >= 0.7) return "#16a34a";
    if (score >= 0.5) return "#eab308";
    if (score >= 0.3) return "#f97316";
    return "#dc2626";
}
