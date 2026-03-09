import {
    Application,
    ChatMessage,
    DecisionVersion,
    StepLog,
} from "@/types";

const BASE_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000") + "/api/v1";

async function apiFetch<T = any>(path: string, options?: RequestInit): Promise<T> {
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

// ─── Health ───────────────────────────────────────────────────────────────────

export async function checkHealth(): Promise<{ status: string }> {
    return apiFetch("/health");
}

// ─── Applications ─────────────────────────────────────────────────────────────

export async function listApplications(params?: {
    status?: string;
    limit?: number;
    offset?: number;
}): Promise<Application[]> {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.limit !== undefined) qs.set("limit", String(params.limit));
    if (params?.offset !== undefined) qs.set("offset", String(params.offset));
    const query = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch(`/applications${query}`);
}

export async function createApplication(data: {
    company_name: string;
    created_by?: string;
    pan_number?: string;
    contact_email?: string;
    requested_loan_amount?: number;
    loan_purpose?: string;
    document_paths?: string[];
}): Promise<Application> {
    return apiFetch("/applications", {
        method: "POST",
        body: JSON.stringify(data),
    });
}

export async function getApplication(id: string): Promise<Application> {
    return apiFetch(`/applications/${id}`);
}

export async function startAnalysis(id: string): Promise<{ application_id: string; status: string; message: string }> {
    return apiFetch(`/applications/${id}/start-analysis`, { method: "POST" });
}

// ─── Documents ────────────────────────────────────────────────────────────────

export async function uploadDocuments(
    id: string,
    files: File[]
): Promise<{ application_id: string; uploaded_count: number; paths: string[] }> {
    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));
    const res = await fetch(`${BASE_URL}/applications/${id}/upload-documents`, {
        method: "POST",
        body: formData,
        // No Content-Type header — browser sets multipart/form-data boundary
    });
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail ?? "Upload failed");
    }
    return res.json();
}

// ─── Agent Steps ──────────────────────────────────────────────────────────────

export async function getStepLogs(id: string): Promise<StepLog[]> {
    return apiFetch(`/applications/${id}/agent-steps`);
}

// ─── Versions ─────────────────────────────────────────────────────────────────

export async function getVersions(id: string): Promise<DecisionVersion[]> {
    return apiFetch(`/applications/${id}/versions`);
}

export async function approveVersion(
    appId: string,
    versionNumber: number
): Promise<{ version_id: string; version_number: number; status: string; message: string }> {
    return apiFetch(`/applications/${appId}/versions/${versionNumber}/approve`, {
        method: "POST",
    });
}

export async function rejectVersion(
    appId: string,
    versionNumber: number
): Promise<{ version_id: string; version_number: number; status: string; message: string }> {
    return apiFetch(`/applications/${appId}/versions/${versionNumber}/reject`, {
        method: "POST",
    });
}

// ─── Chat ─────────────────────────────────────────────────────────────────────

export async function sendChatMessage(id: string, message: string): Promise<any> {
    return apiFetch(`/applications/${id}/chat`, {
        method: "POST",
        body: JSON.stringify({ message }),
    });
}

export async function getChatHistory(id: string): Promise<ChatMessage[]> {
    return apiFetch(`/applications/${id}/chat`);
}

// ─── HITL ─────────────────────────────────────────────────────────────────────

export async function resumeHITL(
    id: string,
    correctionPayload: Record<string, any>
): Promise<DecisionVersion> {
    return apiFetch(`/applications/${id}/resume`, {
        method: "POST",
        body: JSON.stringify(correctionPayload),
    });
}

export async function escalateToHITL(id: string): Promise<void> {
    return apiFetch(`/applications/${id}/escalate`, { method: "POST" });
}

// ─── Report ───────────────────────────────────────────────────────────────────

export async function downloadReport(id: string): Promise<void> {
    const res = await fetch(`${BASE_URL}/applications/${id}/report`);
    if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail ?? "Failed to generate report");
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const disposition = res.headers.get("Content-Disposition") ?? "";
    const match = disposition.match(/filename="([^"]+)"/);
    a.download = match ? match[1] : `CredAxis_report_${id}.pdf`;
    a.href = url;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}
