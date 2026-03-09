"use client";

import { useQuery } from "@tanstack/react-query";
import { listApplications } from "@/lib/api";
import Link from "next/link";
import { useState, useMemo } from "react";
import { Plus, Search, Building2, FileText } from "lucide-react";
import { formatINR, relativeTime } from "@/lib/formatters";
import ApplicationStatusBadge from "@/components/applications/ApplicationStatusBadge";
import GradeBadge from "@/components/applications/GradeBadge";
import { Application, ApplicationStatus } from "@/types";

const ALL_STATUSES: ApplicationStatus[] = [
    "INITIALIZED", "PROCESSING", "AWAITING_HITL", "SCORED", "UNDER_REVIEW", "APPROVED", "REJECTED", "FAILED"
];

export default function ApplicationsPage() {
    const [search, setSearch] = useState("");
    const [statusFilter, setStatusFilter] = useState<ApplicationStatus | "">("");
    const [sort, setSort] = useState<"newest" | "oldest" | "name">("newest");
    const [page, setPage] = useState(0);
    const LIMIT = 20;

    const { data: allApps = [], isLoading } = useQuery({
        queryKey: ["applications"],
        queryFn: () => listApplications({ limit: 100 }),
        refetchInterval: 10_000,
    });

    const now = new Date();
    const thisMonth = allApps.filter(
        (a) => a.status === "APPROVED" && new Date(a.created_at).getMonth() === now.getMonth()
    );

    const filtered = useMemo(() => {
        let apps = [...allApps];
        if (search) apps = apps.filter((a) => a.company_name.toLowerCase().includes(search.toLowerCase()));
        if (statusFilter) apps = apps.filter((a) => a.status === statusFilter);
        if (sort === "newest") apps.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
        if (sort === "oldest") apps.sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime());
        if (sort === "name") apps.sort((a, b) => a.company_name.localeCompare(b.company_name));
        return apps;
    }, [allApps, search, statusFilter, sort]);

    const paginated = filtered.slice(page * LIMIT, (page + 1) * LIMIT);

    const kpis = [
        { label: "Total Applications", value: allApps.length, color: "#5c3317", icon: FileText },
        { label: "Processing", value: allApps.filter(a => a.status === "PROCESSING").length, color: "#1d4ed8", icon: Building2, pulse: true },
        { label: "Awaiting Review", value: allApps.filter(a => a.status === "AWAITING_HITL").length, color: "#d97706", icon: Building2, pulseAmber: true },
        { label: "Approved This Month", value: thisMonth.length, color: "#16a34a", icon: Building2 },
    ];

    return (
        <div className="p-8 max-w-[1400px] mx-auto">
            {/* Header */}
            <div className="flex items-center justify-between mb-8">
                <div>
                    <h1 className="text-2xl font-bold" style={{ color: "#2c1810", fontFamily: "'Playfair Display', serif" }}>
                        Loan Applications
                    </h1>
                    <p className="text-sm mt-1" style={{ color: "#8b6f5e" }}>
                        Manage and review all corporate loan applications
                    </p>
                </div>
                <Link
                    href="/applications/new"
                    className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold text-white transition-all no-underline"
                    style={{ background: "#5c3317" }}
                    onMouseEnter={(e) => ((e.currentTarget as HTMLElement).style.background = "#7a4520")}
                    onMouseLeave={(e) => ((e.currentTarget as HTMLElement).style.background = "#5c3317")}
                >
                    <Plus className="w-4 h-4" />
                    New Application
                </Link>
            </div>

            {/* KPI Cards */}
            <div className="grid grid-cols-4 gap-4 mb-8">
                {kpis.map(({ label, value, color, pulse, pulseAmber }) => (
                    <div
                        key={label}
                        className="card-cream p-5 rounded-xl"
                    >
                        <p className="text-xs font-medium uppercase tracking-wide mb-2" style={{ color: "#8b6f5e" }}>
                            {label}
                        </p>
                        <div className="flex items-end gap-2">
                            <span
                                className={`text-3xl font-bold font-mono ${pulse ? "animate-pulse-blue" : ""} ${pulseAmber ? "animate-pulse-amber" : ""}`}
                                style={{ color }}
                            >
                                {value}
                            </span>
                        </div>
                    </div>
                ))}
            </div>

            {/* Filter Bar */}
            <div className="flex items-center gap-3 mb-6">
                <div className="relative flex-1 max-w-xs">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: "#a0622a" }} />
                    <input
                        className="w-full pl-9 pr-4 py-2 text-sm rounded-lg border focus:outline-none focus:ring-2"
                        style={{ borderColor: "#ddc5a2", background: "#faf5ef", color: "#2c1810" }}
                        placeholder="Search company..."
                        value={search}
                        onChange={(e) => { setSearch(e.target.value); setPage(0); }}
                    />
                </div>
                <select
                    className="px-3 py-2 text-sm rounded-lg border focus:outline-none"
                    style={{ borderColor: "#ddc5a2", background: "#faf5ef", color: "#2c1810" }}
                    value={statusFilter}
                    onChange={(e) => { setStatusFilter(e.target.value as ApplicationStatus | ""); setPage(0); }}
                >
                    <option value="">All Statuses</option>
                    {ALL_STATUSES.map((s) => (
                        <option key={s} value={s}>{s.replace(/_/g, " ")}</option>
                    ))}
                </select>
                <select
                    className="px-3 py-2 text-sm rounded-lg border focus:outline-none"
                    style={{ borderColor: "#ddc5a2", background: "#faf5ef", color: "#2c1810" }}
                    value={sort}
                    onChange={(e) => setSort(e.target.value as "newest" | "oldest" | "name")}
                >
                    <option value="newest">Newest First</option>
                    <option value="oldest">Oldest First</option>
                    <option value="name">Company A–Z</option>
                </select>
            </div>

            {/* Table */}
            <div className="card-cream rounded-xl overflow-hidden">
                <div className="overflow-x-auto">
                    <table className="w-full">
                        <thead>
                            <tr style={{ borderBottom: "1px solid #ede0cc" }}>
                                {["Company", "Requested Amount", "Status", "Stage", "Submitted", "Actions"].map((h, idx) => (
                                    <th
                                        key={`header-${idx}`}
                                        className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wide"
                                        style={{ color: "#8b6f5e", background: "#f5ede0" }}
                                    >
                                        {h}
                                    </th>
                                ))}
                            </tr>
                        </thead>
                        <tbody>
                            {isLoading ? (
                                Array.from({ length: 5 }).map((_, i) => (
                                    <tr key={`loading-${i}`} style={{ borderBottom: "1px solid #f0e8db" }}>
                                        {Array.from({ length: 6 }).map((_, j) => (
                                            <td key={`loading-cell-${i}-${j}`} className="px-5 py-4">
                                                <div className="h-4 rounded animate-pulse" style={{ background: "#ede0cc", width: j === 0 ? "70%" : "60%" }} />
                                            </td>
                                        ))}
                                    </tr>
                                ))
                            ) : paginated.length === 0 ? (
                                <tr>
                                    <td colSpan={6} className="px-5 py-16 text-center">
                                        <FileText className="w-10 h-10 mx-auto mb-3" style={{ color: "#c4a882" }} />
                                        <p className="font-semibold mb-1" style={{ color: "#5c3317" }}>No applications yet</p>
                                        <p className="text-sm mb-4" style={{ color: "#8b6f5e" }}>Create your first one to get started</p>
                                        <Link
                                            href="/applications/new"
                                            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold text-white no-underline"
                                            style={{ background: "#5c3317" }}
                                        >
                                            <Plus className="w-4 h-4" /> New Application
                                        </Link>
                                    </td>
                                </tr>
                            ) : (
                                paginated.map((app) => (
                                    <ApplicationRow key={app.application_id} app={app} />
                                ))
                            )}
                        </tbody>
                    </table>
                </div>

                {/* Pagination */}
                {filtered.length > LIMIT && (
                    <div className="flex items-center justify-between px-5 py-3" style={{ borderTop: "1px solid #ede0cc" }}>
                        <p className="text-xs" style={{ color: "#8b6f5e" }}>
                            Showing {page * LIMIT + 1}–{Math.min((page + 1) * LIMIT, filtered.length)} of {filtered.length}
                        </p>
                        <div className="flex gap-2">
                            <button
                                disabled={page === 0}
                                onClick={() => setPage((p) => p - 1)}
                                className="px-3 py-1.5 text-xs rounded-lg border disabled:opacity-40 transition"
                                style={{ borderColor: "#ddc5a2", color: "#5c3317" }}
                            >
                                Previous
                            </button>
                            <button
                                disabled={(page + 1) * LIMIT >= filtered.length}
                                onClick={() => setPage((p) => p + 1)}
                                className="px-3 py-1.5 text-xs rounded-lg border disabled:opacity-40 transition"
                                style={{ borderColor: "#ddc5a2", color: "#5c3317" }}
                            >
                                Next
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

function ApplicationRow({ app }: { app: Application }) {
    const borderColor =
        app.status === "PROCESSING"
            ? "#3b82f6"
            : app.status === "AWAITING_HITL"
                ? "#d97706"
                : "transparent";

    return (
        <tr
            style={{ borderBottom: "1px solid #f0e8db", borderLeft: `3px solid ${borderColor}` }}
            className="transition-colors hover:bg-amber-50/30"
        >
            <td className="px-5 py-4">
                <p className="font-semibold text-sm" style={{ color: "#2c1810" }}>{app.company_name}</p>
                {app.pan_number && (
                    <p className="text-xs font-mono mt-0.5" style={{ color: "#8b6f5e" }}>{app.pan_number}</p>
                )}
            </td>
            <td className="px-5 py-4">
                <span className="text-sm font-mono font-medium" style={{ color: "#2c1810" }}>
                    {typeof app.requested_loan_amount === 'number' && app.requested_loan_amount > 0
                        ? formatINR(app.requested_loan_amount, true)
                        : "—"}
                </span>
            </td>
            <td className="px-5 py-4">
                <ApplicationStatusBadge status={app.status} />
            </td>
            <td className="px-5 py-4">
                {app.analysis_progress_stage ? (
                    <span className="text-xs font-medium" style={{ color: "#5c3317" }}>
                        {app.analysis_progress_stage.replace(/_/g, " ")}
                    </span>
                ) : (
                    <span className="text-xs" style={{ color: "#c4a882" }}>—</span>
                )}
            </td>
            <td className="px-5 py-4">
                <span className="text-xs" style={{ color: "#8b6f5e" }}>
                    {relativeTime(app.created_at)}
                </span>
            </td>
            <td className="px-5 py-4">
                <Link
                    href={`/applications/${app.application_id}`}
                    className="px-3 py-1.5 text-xs font-semibold rounded-lg no-underline transition-all"
                    style={{ background: "#f5ede0", color: "#5c3317", border: "1px solid #ddc5a2" }}
                    onMouseEnter={(e) => ((e.currentTarget as HTMLElement).style.background = "#ede0cc")}
                    onMouseLeave={(e) => ((e.currentTarget as HTMLElement).style.background = "#f5ede0")}
                >
                    Review →
                </Link>
            </td>
        </tr>
    );
}
