"use client";

import React from "react";

import { StatusBadge } from "@/components/incident/StatusBadge";
import { ActionProposal, ActorRole } from "@/lib/api";

interface ActionCenterPaneProps {
  actions: ActionProposal[];
  actorRole: ActorRole;
  busy: boolean;
  rationales: Record<string, string>;
  onRationaleChange: (actionId: string, value: string) => void;
  onCompileAction: () => void;
  onDecide: (actionId: string, decision: "approved" | "rejected") => void;
  onAcknowledge: (actionId: string) => void;
  onIssueQr: (actionId: string) => void;
}

export function ActionCenterPane({
  actions,
  actorRole,
  busy,
  rationales,
  onRationaleChange,
  onCompileAction,
  onDecide,
  onAcknowledge,
  onIssueQr,
}: ActionCenterPaneProps) {
  return (
    <section className="flex flex-col rounded-lg border border-slate-800 bg-slate-900/75 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2.5">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">
            4. Action Center &amp; Human Approval ({actions.length})
          </h2>
          <p className="text-[11px] text-slate-400">
            Active role: <span className="font-mono text-sky-300">{actorRole}</span>
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={onCompileAction}
          className="rounded bg-emerald-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
        >
          Compile Action Proposal
        </button>
      </div>

      <div className="space-y-3">
        {actions.length === 0 ? (
          <p className="text-xs text-slate-400">
            No action proposal compiled yet. Click &quot;Compile Action Proposal&quot;.
          </p>
        ) : (
          actions.map((act) => (
            <div
              key={act.id}
              className="rounded border border-slate-800 bg-slate-950/70 p-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-slate-100">{act.title}</span>
                <StatusBadge status={act.gate_status} />
              </div>

              {act.blocking_reasons.length > 0 && (
                <div className="mt-2 rounded border border-rose-900/60 bg-rose-950/30 p-2 text-[11px] text-rose-200">
                  <p className="font-semibold">Gate Blockers:</p>
                  <ul className="mt-1 list-disc pl-4">
                    {act.blocking_reasons.map((r, idx) => (
                      <li key={idx}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}

              <pre className="mt-2 overflow-x-auto rounded border border-slate-800 bg-slate-900 p-2 text-[11px] text-slate-200">
                {JSON.stringify(act.payload, null, 2)}
              </pre>

              <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                <span>Allowed roles: {act.required_roles.join(", ")}</span>
              </div>

              <div className="mt-2.5 space-y-2 border-t border-slate-800 pt-2.5">
                <input
                  type="text"
                  aria-label={`Human decision rationale for ${act.title}`}
                  value={rationales[act.id] || ""}
                  onChange={(e) => onRationaleChange(act.id, e.target.value)}
                  placeholder="Human decision rationale (required to approve/reject)..."
                  className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onDecide(act.id, "approved")}
                    className="rounded bg-emerald-600 px-3 py-1 text-[11px] font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onDecide(act.id, "rejected")}
                    className="rounded bg-rose-700 px-3 py-1 text-[11px] font-semibold text-white hover:bg-rose-600 disabled:opacity-50"
                  >
                    Reject
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onAcknowledge(act.id)}
                    className="rounded border border-slate-700 bg-slate-800 px-3 py-1 text-[11px] text-slate-200 hover:border-sky-500 disabled:opacity-50"
                  >
                    Acknowledge
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => onIssueQr(act.id)}
                    className="rounded border border-sky-700 bg-sky-950/60 px-3 py-1 text-[11px] font-semibold text-sky-200 hover:bg-sky-900/70 disabled:opacity-50"
                  >
                    Generate Handoff QR
                  </button>
                </div>
              </div>

              {act.approvals.length > 0 && (
                <div className="mt-2.5 border-t border-slate-800 pt-2 text-[11px] text-slate-400">
                  {act.approvals.map((ap) => (
                    <div key={ap.id} className="flex justify-between">
                      <span>
                        <strong className="text-slate-200">{ap.decision}</strong> by{" "}
                        {ap.actor_id} ({ap.actor_role}): &ldquo;{ap.rationale}&rdquo;
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </section>
  );
}
