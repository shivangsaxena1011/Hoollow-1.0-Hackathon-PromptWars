"use client";

import { useParams } from "next/navigation";
import React, { useEffect, useState } from "react";

import { useActor } from "@/components/auth/RoleProvider";
import { OpsShell } from "@/components/layout/OpsShell";
import { apiRequest, AuditHistory } from "@/lib/api";

export default function AuditHistoryPage() {
  const params = useParams<{ id: string }>();
  const incidentId = params.id;
  const { actor } = useActor();
  const [audit, setAudit] = useState<AuditHistory | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<AuditHistory>(`/incidents/${incidentId}/audit`, {}, actor)
      .then(setAudit)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load audit log"));
  }, [incidentId, actor]);

  return (
    <OpsShell incidentId={incidentId}>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold text-slate-100">Hash-Chained Audit History</h2>
            <p className="text-xs text-slate-400">
              Append-only SHA-256 canonical event chain with automatic PII/secret redaction.
            </p>
          </div>
          {audit && (
            <span
              className={`rounded border px-3 py-1 text-xs font-semibold ${
                audit.chain_valid
                  ? "border-emerald-700 bg-emerald-950/60 text-emerald-300"
                  : "border-rose-700 bg-rose-950/70 text-rose-200"
              }`}
            >
              {audit.chain_valid
                ? `SHA-256 CHAIN VERIFIED (${audit.checked_count} events)`
                : `TAMPER DETECTED: ${audit.reason}`}
            </span>
          )}
        </div>

        {error && (
          <div className="rounded border border-rose-800 bg-rose-950/60 px-4 py-2 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-900/80">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-slate-950/60 text-[11px] uppercase text-slate-400">
              <tr>
                <th scope="col" className="px-4 py-2.5">Timestamp</th>
                <th scope="col" className="px-4 py-2.5">Event Type</th>
                <th scope="col" className="px-4 py-2.5">Actor</th>
                <th scope="col" className="px-4 py-2.5">Payload (Redacted)</th>
                <th scope="col" className="px-4 py-2.5">Event Hash</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {audit?.events.map((ev) => (
                <tr key={ev.id} className="hover:bg-slate-800/40">
                  <td className="whitespace-nowrap px-4 py-2.5 font-mono text-[11px] text-slate-400">
                    {new Date(ev.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 font-semibold text-sky-300">{ev.event_type}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-300">{ev.actor_id}</td>
                  <td className="px-4 py-2.5 font-mono text-[11px] text-slate-300">
                    {JSON.stringify(ev.redacted_payload)}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-[10px] text-slate-400">
                    <div>curr: {ev.event_hash.slice(0, 16)}...</div>
                    <div className="text-slate-500">prev: {ev.prev_event_hash.slice(0, 16)}...</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </OpsShell>
  );
}
