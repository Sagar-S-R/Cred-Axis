"use client";

import { cn } from "@/lib/utils";
import { ApplicationStatus } from "@/types";
import { statusBg, statusBorder, statusColor, statusTextColor } from "@/lib/colors";
import { statusLabel } from "@/lib/formatters";

interface Props {
    status: ApplicationStatus;
    size?: "sm" | "md" | "lg";
    pulse?: boolean;
    className?: string;
}

export default function ApplicationStatusBadge({ status, size = "md", pulse, className }: Props) {
    const isPulsing =
        pulse !== false &&
        (status === "PROCESSING" || status === "AWAITING_HITL");

    return (
        <span
            className={cn(
                "inline-flex items-center gap-1.5 rounded-full font-medium border",
                size === "sm" && "text-xs px-2 py-0.5",
                size === "md" && "text-xs px-2.5 py-1",
                size === "lg" && "text-sm px-3 py-1.5 font-semibold",
                className
            )}
            style={{
                background: statusBg(status),
                color: statusTextColor(status),
                borderColor: statusBorder(status),
            }}
        >
            {isPulsing && (
                <span
                    className="relative inline-flex w-1.5 h-1.5 rounded-full flex-shrink-0"
                    style={{ background: statusColor(status) }}
                >
                    <span
                        className="absolute inline-flex w-full h-full rounded-full animate-ping opacity-75"
                        style={{ background: statusColor(status) }}
                    />
                </span>
            )}
            {statusLabel(status)}
        </span>
    );
}
