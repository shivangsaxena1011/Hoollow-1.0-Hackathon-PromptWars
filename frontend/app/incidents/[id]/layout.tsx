import React, { Suspense } from "react";

export default function IncidentLayout({ children }: { children: React.ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-slate-950 p-6 text-xs text-slate-400">
          Loading incident workspace...
        </div>
      }
    >
      {children}
    </Suspense>
  );
}
