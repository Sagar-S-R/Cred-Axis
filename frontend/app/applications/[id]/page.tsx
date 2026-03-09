"use client";

import React, { useState, useRef, useEffect, useMemo } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
    getApplication,
    getVersions,
    getChatHistory,
    sendChatMessage,
    startAnalysis,
    resumeHITL,
    escalateToHITL,
    approveVersion,
    rejectVersion,
} from "@/lib/api";
import { Application, ApplicationStatus, DecisionVersion } from "@/types";
import { formatINR, relativeTime, featureLabel } from "@/lib/formatters";
import ApplicationStatusBadge from "@/components/applications/ApplicationStatusBadge";
import GradeBadge from "@/components/applications/GradeBadge";
import Link from "next/link";
import { toast } from "sonner";
import {
    ChevronLeft, Play, Loader2, CheckCircle2, AlertTriangle,
    XCircle, Send, RotateCcw, MessageSquare, Download, UserCheck,
} from "lucide-react";
import { downloadReport } from "@/lib/api";

const POLLING_STATUSES: ApplicationStatus[] = ["PROCESSING", "AWAITING_HITL"];

// ── Download Report Button ─────────────────────────────────────────────────

function DownloadReportButton({ appId }: { appId: string }) {
    const [loading, setLoading] = useState(false);

    const handleDownload = async () => {
        setLoading(true);
        try {
            await downloadReport(appId);
        } catch (e) {
            toast.error(e instanceof Error ? e.message : "Failed to generate report");
        } finally {
            setLoading(false);
        }
    };

    return (
        <button
            onClick={handleDownload}
            disabled={loading}
            className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition disabled:opacity-40"
            style={{ border: "1.5px solid #c4a882", color: "#5c3317", background: "transparent" }}
            onMouseEnter={(e) => !loading && ((e.currentTarget as HTMLElement).style.background = "#f5ede0")}
            onMouseLeave={(e) => !loading && ((e.currentTarget as HTMLElement).style.background = "transparent")}
        >
            {loading
                ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                : <Download className="w-3.5 h-3.5" />}
            {loading ? "Generating…" : "Download Report"}
        </button>
    );
}

// ── Assessment (Version) Card — everything visible, nothing expandable ─────────

function AssessmentCard({
    version, isActive, onApprove, onReject, loading,
}: {
    version: DecisionVersion; isActive: boolean;
    onApprove: () => void; onReject: () => void; loading: boolean;
}) {
    const isPending  = version.status === "PENDING";
    const isApproved = version.status === "APPROVED";
    const isRejected = version.status === "REJECTED";

    const borderCol = isApproved ? "#86efac" : isRejected ? "#fca5a5" : "#ede0cc";
    const bgCol     = isApproved ? "#f0fdf4" : isRejected ? "#fef2f2" : "#faf5ef";

    return (
        <div className="rounded-xl border p-6" style={{ background: bgCol, borderColor: borderCol }}>

            {/* Header row */}
            <div className="flex items-center justify-between mb-5 flex-wrap gap-2">
                <div className="flex items-center gap-2">
                    <span className="text-sm font-bold" style={{ color: "#2c1810" }}>
                        Assessment {version.version_number > 1 ? `(Revision ${version.version_number})` : ""}
                    </span>
                    {!isPending && (
                        <span
                            className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold"
                            style={{ background: isApproved ? "#dcfce7" : "#fee2e2", color: isApproved ? "#15803d" : "#991b1b" }}
                        >
                            {isApproved ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                            {isApproved ? "Sanctioned" : "Declined"}
                        </span>
                    )}
                </div>
                <span className="text-xs" style={{ color: "#8b6f5e" }}>{relativeTime(version.created_at)}</span>
            </div>

            {/* Main score cards */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
                {version.risk_score != null && (
                    <div className="p-3 rounded-xl" style={{ background: "rgba(255,255,255,0.75)", border: "1px solid #ede0cc" }}>
                        <p className="text-xs mb-1" style={{ color: "#8b6f5e" }}>Risk Score</p>
                        <p className="text-2xl font-bold font-mono" style={{ color: "#2c1810" }}>
                            {(version.risk_score * 100).toFixed(1)}<span className="text-sm font-normal">%</span>
                        </p>
                    </div>
                )}
                {version.risk_grade && (
                    <div className="p-3 rounded-xl" style={{ background: "rgba(255,255,255,0.75)", border: "1px solid #ede0cc" }}>
                        <p className="text-xs mb-1.5" style={{ color: "#8b6f5e" }}>Grade</p>
                        <GradeBadge grade={version.risk_grade} size="md" />
                    </div>
                )}
                {version.interest_rate != null && (
                    <div className="p-3 rounded-xl" style={{ background: "rgba(255,255,255,0.75)", border: "1px solid #ede0cc" }}>
                        <p className="text-xs mb-1" style={{ color: "#8b6f5e" }}>Interest Rate</p>
                        <p className="text-2xl font-bold font-mono" style={{ color: "#2c1810" }}>
                            {version.interest_rate > 1 ? version.interest_rate.toFixed(2) : (version.interest_rate * 100).toFixed(2)}
                            <span className="text-sm font-normal">%</span>
                        </p>
                    </div>
                )}
                {version.approved_limit != null && (
                    <div className="p-3 rounded-xl" style={{ background: "rgba(255,255,255,0.75)", border: "1px solid #ede0cc" }}>
                        <p className="text-xs mb-1" style={{ color: "#8b6f5e" }}>Approved Limit</p>
                        <p className="text-xl font-bold font-mono" style={{ color: "#2c1810" }}>
                            {formatINR(version.approved_limit, true)}
                        </p>
                    </div>
                )}
            </div>

            {/* Scoring metrics — shown directly, no expand */}
            {version.feature_snapshot && Object.keys(version.feature_snapshot).length > 0 && (
                <div className="mb-6">
                    <p className="text-xs font-semibold mb-3 uppercase tracking-wider" style={{ color: "#8b6f5e" }}>
                        Scoring Metrics
                    </p>
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                        {Object.entries(version.feature_snapshot).map(([key, val]) => (
                            <div
                                key={key}
                                className="flex justify-between items-center px-3 py-2 rounded-lg text-xs"
                                style={{ background: "rgba(255,255,255,0.6)", border: "1px solid #ede0cc" }}
                            >
                                <span style={{ color: "#5c3317" }}>{featureLabel(key)}</span>
                                <span className="font-mono font-semibold ml-2 flex-shrink-0" style={{ color: "#2c1810" }}>
                                    {typeof val === "number" ? (val > 1 ? val.toFixed(2) : val.toFixed(4)) : String(val)}
                                </span>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Feature Contributions */}
            {!!(version.full_risk_output?.feature_contributions) && (() => {
                const contribs = version.full_risk_output!.feature_contributions as Record<string, number>;
                const entries = Object.entries(contribs).sort(([, a], [, b]) => Math.abs(b) - Math.abs(a));
                if (!entries.length) return null;
                return (
                    <div className="mb-6">
                        <p className="text-xs font-semibold mb-3 uppercase tracking-wider" style={{ color: "#8b6f5e" }}>
                            Risk Driver Contributions
                        </p>
                        <div className="space-y-2">
                            {entries.map(([key, contrib]) => {
                                const pct = Math.abs(contrib) * 100;
                                const isRisk = contrib > 0;
                                return (
                                    <div key={key} className="flex items-center gap-3">
                                        <span className="text-xs w-44 flex-shrink-0" style={{ color: "#5c3317" }}>{featureLabel(key)}</span>
                                        <div className="flex-1 rounded-full h-1.5 overflow-hidden" style={{ background: "#ede0cc" }}>
                                            <div
                                                className="h-full rounded-full transition-all"
                                                style={{ width: `${Math.min(pct * 5, 100)}%`, background: isRisk ? "#c4732a" : "#5c9e7a" }}
                                            />
                                        </div>
                                        <span className="text-xs font-mono w-12 text-right flex-shrink-0" style={{ color: isRisk ? "#a0622a" : "#4a7c59" }}>
                                            {isRisk ? "+" : ""}{(contrib * 100).toFixed(2)}
                                        </span>
                                    </div>
                                );
                            })}
                        </div>
                    </div>
                );
            })()}

            {/* External Intel / Research */}
            {!!(version.full_risk_output?.external_intel) && (() => {
                const intel = version.full_risk_output!.external_intel as Record<string, unknown>;
                const summary = intel.summary as string | undefined;
                const newsFlag = intel.negative_news_flag as boolean | undefined;
                const newsItems = intel.negative_news_items as string[] | undefined;
                const researchNotes = intel.research_notes as string | undefined;
                if (!summary && !researchNotes && !newsItems?.length) return null;
                return (
                    <div className="mb-6 p-4 rounded-xl" style={{ background: "rgba(255,255,255,0.5)", border: "1px solid #ede0cc" }}>
                        <p className="text-xs font-semibold mb-3 uppercase tracking-wider" style={{ color: "#8b6f5e" }}>
                            Market Intelligence
                        </p>
                        {(summary || researchNotes) && (
                            <p className="text-xs leading-relaxed mb-3" style={{ color: "#3d1f0f" }}>
                                {summary || researchNotes}
                            </p>
                        )}
                        {newsFlag !== undefined && (
                            <div className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold mb-2`}
                                style={{ background: newsFlag ? "#fee2e2" : "#dcfce7", color: newsFlag ? "#991b1b" : "#15803d" }}>
                                {newsFlag ? <AlertTriangle className="w-3 h-3" /> : <CheckCircle2 className="w-3 h-3" />}
                                {newsFlag ? "Negative News Detected" : "No Adverse News Found"}
                            </div>
                        )}
                        {newsItems && newsItems.length > 0 && (
                            <ul className="space-y-1 mt-2">
                                {newsItems.map((item, i) => (
                                    <li key={i} className="text-xs flex gap-2 items-start" style={{ color: "#78350f" }}>
                                        <span style={{ color: "#a0622a" }}>·</span>{item}
                                    </li>
                                ))}
                            </ul>
                        )}
                    </div>
                );
            })()}

            {/* Credit Assessment Memo */}
            {!!(version.full_risk_output?.cam_summary) && (() => {
                const cam = version.full_risk_output!.cam_summary as Record<string, unknown>;
                const execSummary = cam.executive_summary as string | undefined;
                const strengths  = cam.credit_strengths as string[] | undefined;
                const risks      = cam.credit_risks as string[] | undefined;
                const covenants  = cam.key_covenants as string[] | undefined;
                const triggers   = cam.monitoring_triggers as string[] | undefined;
                const rec        = cam.recommendation as string | undefined;
                if (!execSummary && !strengths?.length && !risks?.length) return null;
                const recColor   = rec === "APPROVE" ? "#15803d" : rec === "REJECT" ? "#991b1b" : "#92400e";
                const recBg      = rec === "APPROVE" ? "#dcfce7" : rec === "REJECT" ? "#fee2e2" : "#fef3c7";
                return (
                    <div className="mb-6">
                        <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
                            <p className="text-xs font-semibold uppercase tracking-wider" style={{ color: "#8b6f5e" }}>
                                Credit Appraisal Memo
                            </p>
                            {rec && (
                                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold" style={{ background: recBg, color: recColor }}>
                                    {rec.replace(/_/g, " ")}
                                </span>
                            )}
                        </div>
                        {execSummary && (
                            <p className="text-sm leading-relaxed mb-4 p-3 rounded-lg" style={{ background: "rgba(255,255,255,0.6)", border: "1px solid #ede0cc", color: "#2c1810" }}>
                                {execSummary}
                            </p>
                        )}
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
                            {strengths && strengths.length > 0 && (
                                <div>
                                    <p className="text-xs font-semibold mb-2" style={{ color: "#4a7c59" }}>Credit Strengths</p>
                                    <ul className="space-y-1.5">
                                        {strengths.map((s, i) => (
                                            <li key={i} className="flex gap-2 items-start text-xs" style={{ color: "#14532d" }}>
                                                <CheckCircle2 className="w-3 h-3 mt-0.5 flex-shrink-0" style={{ color: "#4a7c59" }} />{s}
                                            </li>
                                        ))}
                                    </ul>
                                </div>
                            )}
                            {risks && risks.length > 0 && (
                                <div>
                                    <p className="text-xs font-semibold mb-2" style={{ color: "#c4732a" }}>Credit Risks</p>
                                    <ul className="space-y-1.5">
                                        {risks.map((r, i) => (
                                            <li key={i} className="flex gap-2 items-start text-xs" style={{ color: "#7c2d12" }}>
                                                <AlertTriangle className="w-3 h-3 mt-0.5 flex-shrink-0" style={{ color: "#c4732a" }} />{r}
                                            </li>
                                        ))}
                                    </ul>
                                </div>
                            )}
                        </div>
                        {covenants && covenants.length > 0 && (
                            <div className="mb-3">
                                <p className="text-xs font-semibold mb-2" style={{ color: "#5c3317" }}>Proposed Covenants</p>
                                <div className="flex flex-wrap gap-1.5">
                                    {covenants.map((c, i) => (
                                        <span key={i} className="px-2.5 py-1 rounded-lg text-xs" style={{ background: "#f0e4d4", color: "#5c3317", border: "1px solid #ddc5a2" }}>{c}</span>
                                    ))}
                                </div>
                            </div>
                        )}
                        {triggers && triggers.length > 0 && (
                            <div>
                                <p className="text-xs font-semibold mb-2" style={{ color: "#5c3317" }}>Early Warning Triggers</p>
                                <div className="flex flex-wrap gap-1.5">
                                    {triggers.map((t, i) => (
                                        <span key={i} className="px-2.5 py-1 rounded-lg text-xs" style={{ background: "#fef3c7", color: "#78350f", border: "1px solid #fde68a" }}>{t}</span>
                                    ))}
                                </div>
                            </div>
                        )}
                    </div>
                );
            })()}

            {/* Action buttons — PENDING only */}
            {isPending && (
                <div className="flex items-center gap-3 pt-4" style={{ borderTop: "1px solid #ede0cc" }}>
                    <button
                        onClick={onApprove}
                        disabled={loading}
                        className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-semibold text-white transition disabled:opacity-40"
                        style={{ background: "#2c1810" }}
                        onMouseEnter={(e) => !loading && ((e.currentTarget as HTMLElement).style.background = "#3d1f0f")}
                        onMouseLeave={(e) => !loading && ((e.currentTarget as HTMLElement).style.background = "#2c1810")}
                    >
                        {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                        Sanction Loan
                    </button>
                    <button
                        onClick={onReject}
                        disabled={loading}
                        className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-semibold transition disabled:opacity-40"
                        style={{ border: "1.5px solid #c4a882", color: "#5c3317", background: "transparent" }}
                        onMouseEnter={(e) => !loading && ((e.currentTarget as HTMLElement).style.background = "#f5ede0")}
                        onMouseLeave={(e) => !loading && ((e.currentTarget as HTMLElement).style.background = "transparent")}
                    >
                        <XCircle className="w-3.5 h-3.5" /> Decline
                    </button>
                </div>
            )}
        </div>
    );
}

// ── Officer Review Panel ──────────────────────────────────────────────────────

function ReviewPanel({
    app, latestVersion, onResume, loading,
}: {
    app: Application; latestVersion?: DecisionVersion;
    onResume: (corrections: Record<string, any>) => void; loading: boolean;
}) {
    const [corrections, setCorrections] = useState<Record<string, string>>({});
    const featureKeys = latestVersion?.feature_snapshot ? Object.keys(latestVersion.feature_snapshot) : [];

    const handleSubmit = () => {
        const parsed: Record<string, number> = {};
        for (const [k, v] of Object.entries(corrections)) {
            if (v.trim()) parsed[k] = parseFloat(v);
        }
        onResume(parsed);
    };

    return (
        <div className="rounded-xl border-2 p-6 mb-6" style={{ borderColor: "#ddc5a2", background: "#fffbf5" }}>
            <div className="flex items-center gap-2.5 mb-4">
                <div className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0" style={{ background: "#fef3c7" }}>
                    <AlertTriangle className="w-4 h-4" style={{ color: "#d97706" }} />
                </div>
                <div>
                    <h3 className="text-sm font-bold" style={{ color: "#2c1810" }}>Officer Verification Required</h3>
                    <p className="text-xs" style={{ color: "#8b6f5e" }}>Verify extracted data before analysis continues.</p>
                </div>
            </div>

            {app.hitl_reason && (
                <p className="text-xs mb-4 px-3 py-2.5 rounded-lg" style={{ background: "#fef3c7", color: "#78350f" }}>
                    {app.hitl_reason}
                </p>
            )}

            {featureKeys.length > 0 && (
                <>
                    <p className="text-xs mb-3 font-medium" style={{ color: "#5c3317" }}>
                        Override values if incorrect — leave blank to accept:
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mb-5">
                        {featureKeys.map((key) => (
                            <div key={key} className="flex items-center gap-2">
                                <label className="text-xs w-36 flex-shrink-0" style={{ color: "#78350f" }}>
                                    {featureLabel(key)}
                                </label>
                                <input
                                    type="number" step="any"
                                    placeholder={String(latestVersion!.feature_snapshot![key] ?? "")}
                                    value={corrections[key] ?? ""}
                                    onChange={(e) => setCorrections((p) => ({ ...p, [key]: e.target.value }))}
                                    className="flex-1 px-3 py-1.5 text-xs rounded-lg border font-mono focus:outline-none"
                                    style={{ borderColor: "#ddc5a2", background: "#fffbf5", color: "#78350f" }}
                                />
                            </div>
                        ))}
                    </div>
                </>
            )}

            <div className="flex gap-2">
                <button
                    onClick={handleSubmit} disabled={loading}
                    className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold text-white transition disabled:opacity-50"
                    style={{ background: "#2c1810" }}
                >
                    {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RotateCcw className="w-3.5 h-3.5" />}
                    Submit & Continue
                </button>
                <button
                    onClick={() => onResume({})} disabled={loading}
                    className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold transition disabled:opacity-50"
                    style={{ border: "1.5px solid #c4a882", color: "#5c3317", background: "transparent" }}
                >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Accept As-Is
                </button>
            </div>
        </div>
    );
}

// ── Override & Queries ────────────────────────────────────────────────────────

function AnalysisQA({ appId, status }: { appId: string; status: ApplicationStatus }) {
    const queryClient = useQueryClient();
    const [message, setMessage] = useState("");
    const messagesEndRef = useRef<HTMLDivElement>(null);

    const { data: messages = [] } = useQuery({
        queryKey: ["chat", appId],
        queryFn: () => getChatHistory(appId),
        refetchInterval: (q) => (q.state.fetchStatus === "fetching" ? false : 3000),
        staleTime: 0,
    });

    const sendMut = useMutation({
        mutationFn: (msg: string) => sendChatMessage(appId, msg),
        onSuccess: () => {
            // refetchQueries forces an immediate fetch (invalidateQueries only marks stale)
            queryClient.refetchQueries({ queryKey: ["chat", appId] });
            queryClient.refetchQueries({ queryKey: ["versions", appId] });
            queryClient.invalidateQueries({ queryKey: ["application", appId] });
            setMessage("");
        },
        onError: (e) => toast.error(e instanceof Error ? e.message : "Failed to send"),
    });

    useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

    const canChat = ["SCORED", "UNDER_REVIEW", "APPROVED"].includes(status);

    return (
        <div className="rounded-xl border" style={{ borderColor: "#ede0cc", background: "#faf5ef" }}>
            <div className="px-5 py-3.5 flex items-center gap-2.5" style={{ borderBottom: "1px solid #ede0cc" }}>
                <MessageSquare className="w-4 h-4" style={{ color: "#a0622a" }} />
                <span className="text-sm font-semibold" style={{ color: "#2c1810" }}>Override & Queries</span>
                <span className="text-xs ml-auto" style={{ color: "#8b6f5e" }}>
                    {canChat ? "Ask questions or request parameter changes" : "Available once scoring completes"}
                </span>
            </div>

            <div className="p-4 max-h-72 overflow-y-auto space-y-3">
                {messages.length === 0 && (
                    <p className="text-xs text-center py-8" style={{ color: "#c4a882" }}>
                        {canChat ? "Send a query or request an override." : "Queries available once assessment completes."}
                    </p>
                )}
                {messages.map((msg) => (
                    <div key={msg.message_id} className={`flex gap-2.5 ${msg.role === "officer" ? "justify-end" : "justify-start"}`}>
                        {msg.role !== "officer" && (
                            <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 text-xs font-bold"
                                style={{ background: "#ede0cc", color: "#5c3317" }}>AI</div>
                        )}
                        <div className="max-w-[80%] rounded-xl px-3.5 py-2.5 text-sm"
                            style={{ background: msg.role === "officer" ? "#2c1810" : "#f0e4d4", color: msg.role === "officer" ? "#fff" : "#2c1810" }}>
                            <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                            <p className="text-xs mt-1 opacity-50">{relativeTime(msg.created_at)}</p>
                        </div>
                        {msg.role === "officer" && (
                            <div className="w-7 h-7 rounded-full flex items-center justify-center flex-shrink-0 text-xs font-bold"
                                style={{ background: "#2c1810", color: "#fff" }}>CO</div>
                        )}
                    </div>
                ))}
                <div ref={messagesEndRef} />
            </div>

            {canChat && (
                <form
                    onSubmit={(e) => { e.preventDefault(); if (message.trim()) sendMut.mutate(message.trim()); }}
                    className="flex items-center gap-2 px-4 py-3"
                    style={{ borderTop: "1px solid #ede0cc" }}
                >
                    <input
                        value={message}
                        onChange={(e) => setMessage(e.target.value)}
                        placeholder="e.g. Adjust current ratio to 2.5 and re-run scoring…"
                        className="flex-1 px-4 py-2.5 text-sm rounded-lg border focus:outline-none"
                        style={{ borderColor: "#ddc5a2", background: "#fff", color: "#2c1810" }}
                        disabled={sendMut.isPending}
                    />
                    <button type="submit" disabled={sendMut.isPending || !message.trim()}
                        className="px-4 py-2.5 rounded-lg text-sm font-semibold text-white transition disabled:opacity-40"
                        style={{ background: "#5c3317" }}>
                        {sendMut.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                    </button>
                </form>
            )}
        </div>
    );
}

// ═══════════════════════════════════════════════════════════════════════════════
// MAIN PAGE
// ═══════════════════════════════════════════════════════════════════════════════

export default function ApplicationDetailPage({ params }: { params: Promise<{ id: string }> }) {
    const resolvedParams = React.use(params);
    const id = resolvedParams.id;
    const queryClient = useQueryClient();

    const { data: app, isLoading: appLoading } = useQuery({
        queryKey: ["application", id],
        queryFn: () => getApplication(id),
        refetchInterval: (query) => {
            const s = query.state.data?.status;
            return s && POLLING_STATUSES.includes(s) ? 3000 : false;
        },
    });

    const { data: versions = [] } = useQuery({
        queryKey: ["versions", id],
        queryFn: () => getVersions(id),
        refetchInterval: () => (app && POLLING_STATUSES.includes(app.status) ? 5000 : false),
        enabled: !!app,
    });

    const startMut = useMutation({
        mutationFn: () => startAnalysis(id),
        onSuccess: () => { toast.success("Analysis started"); queryClient.invalidateQueries({ queryKey: ["application", id] }); },
        onError: (e) => toast.error(e instanceof Error ? e.message : "Failed to start"),
    });

    const resumeMut = useMutation({
        mutationFn: (corrections: Record<string, any>) => resumeHITL(id, corrections),
        onSuccess: () => {
            toast.success("Submitted — analysis resuming");
            queryClient.invalidateQueries({ queryKey: ["application", id] });
            queryClient.invalidateQueries({ queryKey: ["steps", id] });
            queryClient.invalidateQueries({ queryKey: ["versions", id] });
        },
        onError: (e) => toast.error(e instanceof Error ? e.message : "Failed to resume"),
    });

    const escalateMut = useMutation({
        mutationFn: () => escalateToHITL(id),
        onSuccess: () => {
            toast.success("Escalated for manual review");
            queryClient.invalidateQueries({ queryKey: ["application", id] });
        },
        onError: (e) => toast.error(e instanceof Error ? e.message : "Failed to escalate"),
    });

    const [versionActionLoading, setVersionActionLoading] = useState(false);

    const handleApproveVersion = async (versionNum: number) => {
        setVersionActionLoading(true);
        try {
            await approveVersion(id, versionNum);
            toast.success("Loan sanctioned");
            queryClient.invalidateQueries({ queryKey: ["versions", id] });
            queryClient.invalidateQueries({ queryKey: ["application", id] });
        } catch (e) { toast.error("Failed"); }
        finally { setVersionActionLoading(false); }
    };

    const handleRejectVersion = async (versionNum: number) => {
        setVersionActionLoading(true);
        try {
            await rejectVersion(id, versionNum);
            toast.success("Application declined");
            queryClient.invalidateQueries({ queryKey: ["versions", id] });
            queryClient.invalidateQueries({ queryKey: ["application", id] });
        } catch (e) { toast.error("Failed"); }
        finally { setVersionActionLoading(false); }
    };

    const latestVersion  = useMemo(() => versions.length ? [...versions].sort((a, b) => b.version_number - a.version_number)[0] : undefined, [versions]);
    const sortedVersions = useMemo(() => [...versions].sort((a, b) => b.version_number - a.version_number), [versions]);

    const isProcessing = app?.status === "PROCESSING";
    const isHITL       = app?.status === "AWAITING_HITL";

    if (appLoading) {
        return (
            <div className="p-8 max-w-4xl mx-auto space-y-4">
                {[100, 140, 200].map((h, i) => (
                    <div key={i} className="rounded-xl animate-pulse" style={{ background: "#ede0cc", height: h }} />
                ))}
            </div>
        );
    }

    if (!app) {
        return (
            <div className="p-8 max-w-4xl mx-auto text-center py-20">
                <XCircle className="w-12 h-12 mx-auto mb-4" style={{ color: "#c4a882" }} />
                <h2 className="text-lg font-bold" style={{ color: "#2c1810" }}>Application not found</h2>
                <Link href="/applications" className="text-sm mt-3 inline-block" style={{ color: "#a0622a" }}>Back to applications</Link>
            </div>
        );
    }

    return (
        <div className="p-8 max-w-4xl mx-auto">

            {/* Breadcrumb */}
            <div className="flex items-center gap-2 mb-6">
                <Link href="/applications" className="flex items-center gap-1 text-sm no-underline" style={{ color: "#8b6f5e" }}>
                    <ChevronLeft className="w-4 h-4" /> Applications
                </Link>
                <span style={{ color: "#ddc5a2" }}>/</span>
                <span className="text-sm font-medium truncate max-w-xs" style={{ color: "#2c1810" }}>{app.company_name}</span>
            </div>

            {/* Header */}
            <div className="card-cream rounded-xl p-6 mb-6">
                <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                        <h1 className="text-2xl font-bold mb-1" style={{ color: "#2c1810", fontFamily: "'Playfair Display', serif" }}>
                            {app.company_name}
                        </h1>
                        <div className="flex flex-wrap items-center gap-3 text-xs" style={{ color: "#8b6f5e" }}>
                            {app.pan_number && (
                                <span className="font-mono px-2 py-0.5 rounded" style={{ background: "#f0e4d4" }}>{app.pan_number}</span>
                            )}
                            {app.contact_email && <span>{app.contact_email}</span>}
                            {app.loan_purpose && <span>{app.loan_purpose}</span>}
                            <span>Created {relativeTime(app.created_at)}</span>
                        </div>
                    </div>
                    <div className="flex items-center gap-3 flex-wrap">
                        <ApplicationStatusBadge status={app.status} size="md" />
                        {sortedVersions.length > 0 && (
                            <DownloadReportButton appId={id} />
                        )}
                        {(app.status === "SCORED" || app.status === "UNDER_REVIEW") && (
                            <button
                                onClick={() => escalateMut.mutate()}
                                disabled={escalateMut.isPending}
                                className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition disabled:opacity-40"
                                style={{ border: "1.5px solid #d97706", color: "#92400e", background: "transparent" }}
                                onMouseEnter={(e) => !escalateMut.isPending && ((e.currentTarget as HTMLElement).style.background = "#fef3c7")}
                                onMouseLeave={(e) => !escalateMut.isPending && ((e.currentTarget as HTMLElement).style.background = "transparent")}
                            >
                                {escalateMut.isPending
                                    ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                                    : <UserCheck className="w-3.5 h-3.5" />}
                                Flag for Review
                            </button>
                        )}
                        {app.requested_loan_amount && (
                            <div className="text-right">
                                <p className="text-xs" style={{ color: "#8b6f5e" }}>Requested</p>
                                <p className="text-base font-bold font-mono" style={{ color: "#2c1810" }}>
                                    {formatINR(app.requested_loan_amount, true)}
                                </p>
                            </div>
                        )}
                    </div>
                </div>
            </div>

            {/* Initialized */}
            {app.status === "INITIALIZED" && (
                <div className="rounded-xl border p-10 text-center mb-6" style={{ background: "#faf5ef", borderColor: "#ede0cc" }}>
                    <div className="w-14 h-14 rounded-full flex items-center justify-center mx-auto mb-4" style={{ background: "#f0e4d4" }}>
                        <Play className="w-6 h-6" style={{ color: "#5c3317" }} />
                    </div>
                    <h2 className="text-lg font-bold mb-1" style={{ color: "#2c1810" }}>Ready for Assessment</h2>
                    <p className="text-sm mb-5" style={{ color: "#8b6f5e" }}>Documents are uploaded. Begin the credit analysis.</p>
                    <button
                        onClick={() => startMut.mutate()} disabled={startMut.isPending}
                        className="inline-flex items-center gap-2 px-6 py-2.5 rounded-lg text-sm font-semibold text-white transition disabled:opacity-40"
                        style={{ background: "#2c1810" }}
                    >
                        {startMut.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                        Begin Analysis
                    </button>
                </div>
            )}

            {/* Processing notice — compact inline */}
            {isProcessing && (
                <div className="flex items-center gap-2.5 px-4 py-3 rounded-xl mb-6 text-sm"
                    style={{ background: "#faf5ef", border: "1px solid #ede0cc", color: "#5c3317" }}>
                    <Loader2 className="w-4 h-4 animate-spin flex-shrink-0" style={{ color: "#a0622a" }} />
                    <span>Analysis in progress… results will appear below when complete.</span>
                </div>
            )}

            {/* HITL */}
            {isHITL && (
                <ReviewPanel
                    app={app} latestVersion={latestVersion}
                    onResume={(c) => resumeMut.mutate(c)} loading={resumeMut.isPending}
                />
            )}

            {/* Credit assessments */}
            {sortedVersions.length > 0 && (
                <div className="mb-6">
                    <h2 className="text-base font-bold mb-4" style={{ color: "#2c1810", fontFamily: "'Playfair Display', serif" }}>
                        Credit Assessment
                    </h2>
                    <div className="space-y-5">
                        {sortedVersions.map((v) => (
                            <AssessmentCard
                                key={v.version_id}
                                version={v}
                                isActive={v.version_number === app.active_version}
                                onApprove={() => handleApproveVersion(v.version_number)}
                                onReject={() => handleRejectVersion(v.version_number)}
                                loading={versionActionLoading}
                            />
                        ))}
                    </div>
                </div>
            )}

            {/* Override & Queries */}
            <AnalysisQA appId={id} status={app.status} />
        </div>
    );
}
