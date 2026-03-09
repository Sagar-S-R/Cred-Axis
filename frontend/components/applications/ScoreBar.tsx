"use client";

import { formatScore } from "@/lib/formatters";
import { scoreBarColor } from "@/lib/colors";

interface Props {
    score: number;
    showLabel?: boolean;
    barHeight?: number;
}

export default function ScoreBar({ score, showLabel = true, barHeight = 6 }: Props) {
    const pct = Math.round(score * 100 * 10) / 10;
    const color = scoreBarColor(score);

    return (
        <div className="flex items-center gap-2">
            {showLabel && (
                <span className="text-xs font-mono font-medium text-gray-700 w-10 text-right flex-shrink-0">
                    {formatScore(score)}
                </span>
            )}
            <div
                className="flex-1 rounded-full overflow-hidden"
                style={{ height: barHeight, background: "#e5e7eb" }}
            >
                <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{ width: `${pct}%`, background: color }}
                />
            </div>
        </div>
    );
}
