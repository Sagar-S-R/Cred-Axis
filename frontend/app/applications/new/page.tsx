"use client";

import { useState, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { createApplication, uploadDocuments, startAnalysis } from "@/lib/api";
import { formatINRWords } from "@/lib/formatters";
import { ChevronLeft, Upload, FileText, X, CheckCircle2, Loader2 } from "lucide-react";
import Link from "next/link";

const ACCEPTED_TYPES = [
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/webp",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
    "text/csv",
];
const MAX_FILE_SIZE = 50 * 1024 * 1024; // 50MB

const schema = z.object({
    company_name: z.string().min(2, "Company name must be at least 2 characters"),
    pan_number: z
        .string()
        .regex(/^[A-Z]{5}[0-9]{4}[A-Z]$/, "Invalid PAN format (e.g., ABCDE1234F)")
        .or(z.literal("")),
    contact_email: z.string().email("Invalid email").optional().or(z.literal("")),
    requested_loan_amount: z.coerce.number().min(100000, "Minimum loan amount is ₹1,00,000"),
    loan_purpose: z.string().optional(),
});

type FormValues = {
    company_name: string;
    pan_number: string;
    contact_email?: string;
    requested_loan_amount: number;
    loan_purpose?: string;
};

function formatBytes(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
}

export default function NewApplicationPage() {
    const router = useRouter();
    const [submitting, setSubmitting] = useState(false);
    const [submitStage, setSubmitStage] = useState<"idle" | "creating" | "uploading" | "starting">("idle");
    const [files, setFiles] = useState<File[]>([]);
    const [dragActive, setDragActive] = useState(false);
    const fileInputRef = useRef<HTMLInputElement>(null);

    const {
        register,
        handleSubmit,
        watch,
        formState: { errors },
    } = useForm<FormValues>({
        resolver: zodResolver(schema) as any,
        defaultValues: {
            company_name: "",
            pan_number: "",
            contact_email: "",
            requested_loan_amount: 0,
            loan_purpose: "",
        },
    });

    const loanAmount = watch("requested_loan_amount");

    // ─── Drag & Drop Handlers ─────────────────────────────────────────────
    const handleDrag = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === "dragenter" || e.type === "dragover") setDragActive(true);
        if (e.type === "dragleave") setDragActive(false);
    }, []);

    const validateAndAddFiles = useCallback(
        (incoming: FileList | File[]) => {
            const newFiles: File[] = [];
            const errors: string[] = [];
            Array.from(incoming).forEach((f) => {
                if (!ACCEPTED_TYPES.includes(f.type)) {
                    errors.push(`${f.name}: unsupported file type`);
                } else if (f.size > MAX_FILE_SIZE) {
                    errors.push(`${f.name}: exceeds 50MB limit`);
                } else if (files.some((existing) => existing.name === f.name && existing.size === f.size)) {
                    errors.push(`${f.name}: already added`);
                } else {
                    newFiles.push(f);
                }
            });
            if (errors.length) toast.error(errors.join("\n"));
            if (newFiles.length) setFiles((prev) => [...prev, ...newFiles]);
        },
        [files]
    );

    const handleDrop = useCallback(
        (e: React.DragEvent) => {
            e.preventDefault();
            e.stopPropagation();
            setDragActive(false);
            if (e.dataTransfer.files?.length) validateAndAddFiles(e.dataTransfer.files);
        },
        [validateAndAddFiles]
    );

    const handleFileInput = useCallback(
        (e: React.ChangeEvent<HTMLInputElement>) => {
            if (e.target.files?.length) validateAndAddFiles(e.target.files);
            e.target.value = "";
        },
        [validateAndAddFiles]
    );

    const removeFile = (idx: number) => setFiles((prev) => prev.filter((_, i) => i !== idx));

    // ─── Submit ───────────────────────────────────────────────────────────
    const onSubmit = async (values: FormValues) => {
        if (files.length === 0) {
            toast.error("Please upload at least one document");
            return;
        }

        setSubmitting(true);
        try {
            // Step 1: Create application
            setSubmitStage("creating");
            const app = await createApplication({
                company_name: values.company_name,
                pan_number: values.pan_number || undefined,
                contact_email: values.contact_email || undefined,
                requested_loan_amount: values.requested_loan_amount,
                loan_purpose: values.loan_purpose || undefined,
            });

            // Step 2: Upload documents
            setSubmitStage("uploading");
            await uploadDocuments(app.application_id, files);

            // Step 3: Start analysis
            setSubmitStage("starting");
            await startAnalysis(app.application_id);

            toast.success("Application created — analysis started!");
            router.push(`/applications/${app.application_id}`);
        } catch (e: unknown) {
            const msg = e instanceof Error ? e.message : "Failed to create application";
            toast.error(msg);
        } finally {
            setSubmitting(false);
            setSubmitStage("idle");
        }
    };

    const inputClass = "w-full px-3.5 py-2.5 text-sm rounded-lg border focus:outline-none focus:ring-2 transition";
    const inputStyle = { borderColor: "#ddc5a2", background: "#faf5ef", color: "#2c1810" };
    const labelClass = "block text-sm font-semibold mb-1.5";
    const labelStyle = { color: "#5c3317" };
    const errorClass = "text-xs mt-1 text-red-600";

    const stageLabels: Record<string, string> = {
        creating: "Creating application…",
        uploading: "Uploading documents…",
        starting: "Starting analysis…",
    };

    return (
        <div className="p-8 max-w-2xl mx-auto">
            {/* Breadcrumb */}
            <div className="flex items-center gap-2 mb-6">
                <Link href="/applications" className="flex items-center gap-1 text-sm no-underline transition" style={{ color: "#8b6f5e" }}>
                    <ChevronLeft className="w-4 h-4" />
                    Applications
                </Link>
                <span style={{ color: "#c4a882" }}>/</span>
                <span className="text-sm font-medium" style={{ color: "#2c1810" }}>New Application</span>
            </div>

            <div className="card-cream rounded-xl p-8">
                <div className="mb-8">
                    <h1 className="text-2xl font-bold mb-1" style={{ color: "#2c1810", fontFamily: "'Playfair Display', serif" }}>
                        New Loan Application
                    </h1>
                    <p className="text-sm" style={{ color: "#8b6f5e" }}>
                        Upload financial documents and submit for AI-powered credit decisioning
                    </p>
                </div>

                <form onSubmit={handleSubmit(onSubmit)} className="space-y-8">
                    {/* Section 1: Company Information */}
                    <section>
                        <h2 className="text-base font-semibold mb-4 pb-2" style={{ color: "#5c3317", borderBottom: "1px solid #ede0cc" }}>
                            Company Information
                        </h2>
                        <div className="grid grid-cols-2 gap-4">
                            <div className="col-span-2">
                                <label className={labelClass} style={labelStyle}>Company Name *</label>
                                <input
                                    {...register("company_name")}
                                    className={inputClass}
                                    style={inputStyle}
                                    placeholder="Acme Industries Pvt. Ltd."
                                />
                                {errors.company_name && <p className={errorClass}>{errors.company_name.message}</p>}
                            </div>
                            <div>
                                <label className={labelClass} style={labelStyle}>PAN Number</label>
                                <input
                                    {...register("pan_number", {
                                        onChange: (e) => { e.target.value = e.target.value.toUpperCase(); }
                                    })}
                                    className={`${inputClass} font-mono uppercase`}
                                    style={inputStyle}
                                    placeholder="ABCDE1234F"
                                    maxLength={10}
                                />
                                {errors.pan_number && <p className={errorClass}>{errors.pan_number.message}</p>}
                            </div>
                            <div>
                                <label className={labelClass} style={labelStyle}>CFO / Contact Email</label>
                                <input
                                    {...register("contact_email")}
                                    type="email"
                                    className={inputClass}
                                    style={inputStyle}
                                    placeholder="cfo@company.com"
                                />
                                {errors.contact_email && <p className={errorClass}>{errors.contact_email.message}</p>}
                            </div>
                        </div>
                    </section>

                    {/* Section 2: Loan Details */}
                    <section>
                        <h2 className="text-base font-semibold mb-4 pb-2" style={{ color: "#5c3317", borderBottom: "1px solid #ede0cc" }}>
                            Loan Details
                        </h2>
                        <div className="space-y-4">
                            <div>
                                <label className={labelClass} style={labelStyle}>Loan Amount (₹) *</label>
                                <div className="relative">
                                    <span className="absolute left-3.5 top-1/2 -translate-y-1/2 text-sm font-semibold" style={{ color: "#8b6f5e" }}>₹</span>
                                    <input
                                        {...register("requested_loan_amount")}
                                        type="number"
                                        className={`${inputClass} pl-7`}
                                        style={inputStyle}
                                        placeholder="5000000"
                                        min={100000}
                                    />
                                </div>
                                {loanAmount > 0 && (
                                    <p className="text-xs mt-1" style={{ color: "#a0622a" }}>
                                        = {formatINRWords(Number(loanAmount))}
                                    </p>
                                )}
                                {errors.requested_loan_amount && <p className={errorClass}>{errors.requested_loan_amount.message}</p>}
                            </div>
                            <div>
                                <label className={labelClass} style={labelStyle}>Loan Purpose</label>
                                <textarea
                                    {...register("loan_purpose")}
                                    className={`${inputClass} resize-none`}
                                    style={inputStyle}
                                    rows={3}
                                    placeholder="Working capital, machinery purchase, expansion..."
                                />
                            </div>
                        </div>
                    </section>

                    {/* Section 3: Document Upload — Drag & Drop */}
                    <section>
                        <h2 className="text-base font-semibold mb-4 pb-2" style={{ color: "#5c3317", borderBottom: "1px solid #ede0cc" }}>
                            Upload Documents
                        </h2>

                        {/* Drop Zone */}
                        <div
                            className="relative rounded-xl border-2 border-dashed transition-all cursor-pointer"
                            style={{
                                borderColor: dragActive ? "#5c3317" : "#ddc5a2",
                                background: dragActive ? "#f5ede0" : "#faf5ef",
                            }}
                            onDragEnter={handleDrag}
                            onDragOver={handleDrag}
                            onDragLeave={handleDrag}
                            onDrop={handleDrop}
                            onClick={() => fileInputRef.current?.click()}
                        >
                            <input
                                ref={fileInputRef}
                                type="file"
                                multiple
                                accept={ACCEPTED_TYPES.join(",")}
                                onChange={handleFileInput}
                                className="hidden"
                            />
                            <div className="flex flex-col items-center py-10 px-6">
                                <div
                                    className="w-14 h-14 rounded-full flex items-center justify-center mb-4"
                                    style={{ background: dragActive ? "#ede0cc" : "#f5ede0" }}
                                >
                                    <Upload className="w-6 h-6" style={{ color: "#a0622a" }} />
                                </div>
                                <p className="text-sm font-semibold mb-1" style={{ color: "#2c1810" }}>
                                    {dragActive ? "Drop files here" : "Drag & drop files here"}
                                </p>
                                <p className="text-xs" style={{ color: "#8b6f5e" }}>
                                    or <span className="underline font-medium" style={{ color: "#a0622a" }}>browse files</span>
                                </p>
                                <p className="text-xs mt-2" style={{ color: "#c4a882" }}>
                                    PDF, Images, Excel, CSV — max 50 MB each
                                </p>
                            </div>
                        </div>

                        {/* Files List */}
                        {files.length > 0 && (
                            <div className="mt-4 space-y-2">
                                {files.map((file, idx) => (
                                    <div
                                        key={`${file.name}-${file.size}`}
                                        className="flex items-center gap-3 px-3.5 py-2.5 rounded-lg border"
                                        style={{ borderColor: "#ede0cc", background: "#faf5ef" }}
                                    >
                                        <FileText className="w-4 h-4 flex-shrink-0" style={{ color: "#a0622a" }} />
                                        <div className="flex-1 min-w-0">
                                            <p className="text-sm font-medium truncate" style={{ color: "#2c1810" }}>{file.name}</p>
                                            <p className="text-xs" style={{ color: "#8b6f5e" }}>{formatBytes(file.size)}</p>
                                        </div>
                                        <button
                                            type="button"
                                            onClick={(e) => { e.stopPropagation(); removeFile(idx); }}
                                            className="p-1 rounded-md transition hover:bg-red-50"
                                        >
                                            <X className="w-4 h-4" style={{ color: "#dc2626" }} />
                                        </button>
                                    </div>
                                ))}
                                <p className="text-xs font-medium" style={{ color: "#8b6f5e" }}>
                                    {files.length} file{files.length !== 1 ? "s" : ""} selected
                                </p>
                            </div>
                        )}
                    </section>

                    {/* Submit */}
                    <button
                        type="submit"
                        disabled={submitting}
                        className="w-full py-3 rounded-lg text-sm font-semibold text-white transition-all disabled:opacity-60 flex items-center justify-center gap-2"
                        style={{ background: "#5c3317" }}
                        onMouseEnter={(e) => !submitting && ((e.currentTarget as HTMLElement).style.background = "#7a4520")}
                        onMouseLeave={(e) => ((e.currentTarget as HTMLElement).style.background = "#5c3317")}
                    >
                        {submitting ? (
                            <>
                                <Loader2 className="w-4 h-4 animate-spin" />
                                {stageLabels[submitStage] ?? "Submitting…"}
                            </>
                        ) : (
                            <>
                                <CheckCircle2 className="w-4 h-4" />
                                Create & Start Analysis
                            </>
                        )}
                    </button>
                </form>
            </div>
        </div>
    );
}
