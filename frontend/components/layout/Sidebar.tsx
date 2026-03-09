"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { LayoutDashboard, PlusCircle, TrendingUp } from "lucide-react";
import { checkHealth } from "@/lib/api";
import { cn } from "@/lib/utils";

const navItems = [
    { href: "/applications", label: "Dashboard", icon: LayoutDashboard },
    { href: "/applications/new", label: "New Application", icon: PlusCircle },
];

export default function Sidebar() {
    const pathname = usePathname();

    const { data: health } = useQuery({
        queryKey: ["health"],
        queryFn: checkHealth,
        refetchInterval: 30_000,
        retry: 1,
    });

    const isHealthy = !!health?.status;

    return (
        <aside className="sidebar">
            {/* Logo */}
            <div className="px-5 py-6 border-b" style={{ borderColor: "rgba(255,255,255,0.08)" }}>
                <Link href="/applications" className="flex items-center gap-2.5 no-underline">
                    <div
                        className="w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0"
                        style={{ background: "rgba(255,255,255,0.12)" }}
                    >
                        <TrendingUp className="w-4 h-4 text-white" />
                    </div>
                    <div className="sidebar-label">
                        <span
                            className="font-bold text-base text-white tracking-wide"
                            style={{ fontFamily: "'Playfair Display', serif" }}
                        >
                            CredAxis
                        </span>
                        <p className="text-xs mt-0.5" style={{ color: "rgba(255,255,255,0.4)" }}>
                            Credit Decisioning
                        </p>
                    </div>
                </Link>
            </div>

            {/* Navigation */}
            <nav className="flex-1 px-3 py-4 space-y-1">
                <div className="mb-4">
                    <p
                        className="sidebar-label px-2 mb-2 text-xs font-semibold uppercase tracking-widest"
                        style={{ color: "rgba(255,255,255,0.3)" }}
                    >
                        Menu
                    </p>
                    {navItems.map(({ href, label, icon: Icon }) => {
                        const isActive =
                            href === "/applications"
                                ? pathname === "/applications" || (pathname.startsWith("/applications/") && !pathname.endsWith("/new"))
                                : pathname.startsWith(href);

                        return (
                            <Link
                                key={href}
                                href={href}
                                className={cn(
                                    "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-150 no-underline group",
                                    isActive
                                        ? "text-white"
                                        : "text-white/60 hover:text-white/90"
                                )}
                                style={
                                    isActive
                                        ? { background: "rgba(255,255,255,0.12)" }
                                        : {}
                                }
                                onMouseEnter={(e) => {
                                    if (!isActive) {
                                        (e.currentTarget as HTMLElement).style.background = "rgba(255,255,255,0.06)";
                                    }
                                }}
                                onMouseLeave={(e) => {
                                    if (!isActive) {
                                        (e.currentTarget as HTMLElement).style.background = "";
                                    }
                                }}
                            >
                                <Icon className="w-4 h-4 flex-shrink-0" />
                                <span className="sidebar-label">{label}</span>
                            </Link>
                        );
                    })}
                </div>
            </nav>

            {/* Health Status */}
            <div
                className="px-4 py-4 border-t"
                style={{ borderColor: "rgba(255,255,255,0.08)" }}
            >
                <div className="flex items-center gap-2.5">
                    <div className="relative flex-shrink-0">
                        <div
                            className={cn("w-2 h-2 rounded-full", isHealthy ? "bg-green-400" : "bg-red-400")}
                        />
                        {isHealthy && (
                            <div className="absolute inset-0 w-2 h-2 rounded-full bg-green-400 animate-ping opacity-75" />
                        )}
                    </div>
                    <div className="sidebar-label">
                        <p className="text-xs font-medium" style={{ color: "rgba(255,255,255,0.7)" }}>
                            API {isHealthy ? "Online" : "Offline"}
                        </p>
                    </div>
                </div>
            </div>
        </aside>
    );
}
