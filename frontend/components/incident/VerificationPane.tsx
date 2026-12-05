"use client";

import React from "react";

import { StatusBadge } from "@/components/incident/StatusBadge";
import { VerificationBundle } from "@/lib/api";

interface VerificationPaneProps {
  bundle: VerificationBundle | null;
  busy: boolean;
  gapAnswers: Record<string, string>;
  onGapAnswerChange: (gapId: string, value: string) => void;
  onVerify: () => void;
  onResolveGap: (gapId: string) => void;
}

export function VerificationPane({
  bundle,
  busy,
  gapAnswers,
  onGapAnswerChange,
  onVerify,
  onResolveGap,
}: VerificationPaneProps) {
  return (
    <section className="flex flex-col rounded-lg border border-slate-800 bg-slate-900/75 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2.5">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">
            3. Verification Rules &amp; Information Gaps
          </h2>
          <p className="text-[11px] text-slate-400">
            Deterministic evaluation — conflicts preserved, never silently picked
          </p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={onVerify}
          className="rounded border border-sky-700 bg-sky-950/60 px-2.5 py-1 text-[11px] font-semibold text-sky-200 hover:bg-sky-900/70 disabled:opacity-50"
        >
          Run Verification
        </button>
      </div>

      <div className="space-y-2.5">
        {bundle?.verifications.map((v) => (
          <div
            key={v.id}
            className="rounded border border-slate-800 bg-slate-950/70 p-2.5 text-xs"
          >
            <div className="flex items-center justify-between">
              <span className="font-mono font-semibold text-slate-200">
                {v.rule_id} <span className="text-slate-500">v{v.rule_version}</span>
              </span>
              <StatusBadge status={v.status} />
            </div>
            <p className="mt-1 text-[11px] text-slate-300">{v.explanation}</p>
          </div>
        ))}

        {bundle && bundle.gaps.length > 0 && (
          <div className="border-t border-slate-800 pt-3">
            <p className="mb-2 text-[11px] font-semibold uppercase text-slate-400">
              Domain Required Fields ({bundle.gaps.filter((g) => !g.resolved).length} open)
            </p>
            <div className="space-y-2">
              {bundle.gaps.map((g) => (
                <div
                  key={g.id}
                  className="rounded border border-slate-800 bg-slate-950/70 p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-slate-200">
                      {g.field_key} ({g.severity})
                    </span>
                    <span
                      className={`text-[10px] font-semibold uppercase ${
                        g.resolved ? "text-emerald-300" : "text-amber-300"
                      }`}
                    >
                      {g.resolved ? "RESOLVED" : "MISSING"}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400">{g.prompt_question}</p>
                  {!g.resolved && (
                    <div className="mt-2 flex gap-2">
                      <input
                        type="text"
                        aria-label={`Provide ${g.field_key}`}
                        value={gapAnswers[g.id] || ""}
                        onChange={(e) => onGapAnswerChange(g.id, e.target.value)}
                        placeholder={`Provide ${g.field_key}...`}
                        className="flex-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                      />
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => onResolveGap(g.id)}
                        className="rounded bg-amber-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-amber-500 disabled:opacity-50"
                      >
                        Resolve Gap
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
