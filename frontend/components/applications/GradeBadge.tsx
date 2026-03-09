"use client";

import { cn } from "@/lib/utils";
import { gradeBg, gradeColor, gradeTextColor } from "@/lib/colors";

interface Props {
    grade: string;
    size?: "sm" | "md" | "lg";
    className?: string;
}

export default function GradeBadge({ grade, size = "md", className }: Props) {
    return (
        <span
            className={cn(
                "inline-flex items-center justify-center rounded-md font-bold border",
                size === "sm" && "text-xs px-1.5 py-0.5 min-w-8",
                size === "md" && "text-sm px-2 py-0.5 min-w-10",
                size === "lg" && "text-lg px-3 py-1 min-w-14",
                className
            )}
            style={{
                background: gradeBg(grade),
                color: gradeTextColor(grade),
                borderColor: gradeColor(grade) + "40",
            }}
        >
            {grade}
        </span>
    );
}
