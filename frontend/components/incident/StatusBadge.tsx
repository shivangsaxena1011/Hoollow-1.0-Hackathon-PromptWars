"use client";

import React from "react";

const STATUS_STYLES: Record<string, string> = {
  pass: "border-emerald-800 bg-emerald-950/60 text-emerald-300",
  verified: "border-emerald-800 bg-emerald-950/60 text-emerald-300",
  ready_for_approval: "border-emerald-800 bg-emerald-950/60 text-emerald-300",
  approved: "border-emerald-700 bg-emerald-900/60 text-emerald-200",
  acknowledged: "border-sky-700 bg-sky-900/60 text-sky-200",
  warning: "border-amber-800 bg-amber-950/60 text-amber-300",
  stale: "border-amber-800 bg-amber-950/60 text-amber-300",
  superseded: "border-slate-700 bg-slate-800 text-slate-400",
  conflict: "border-rose-800 bg-rose-950/60 text-rose-300",
  conflicted: "border-rose-800 bg-rose-950/60 text-rose-300",
  safety_concern: "border-rose-700 bg-rose-950/80 text-rose-200",
  blocked: "border-rose-800 bg-rose-950/60 text-rose-300",
  rejected: "border-rose-800 bg-rose-950/60 text-rose-300",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
        STATUS_STYLES[status] || "border-slate-700 bg-slate-800 text-slate-300"
      }`}
    >
      {status}
    </span>
  );
}
