"use client";

import React from "react";

import { StatusBadge } from "@/components/incident/StatusBadge";
import { Claim, TimelineEvent } from "@/lib/api";

interface ClaimsTimelinePaneProps {
  claims: Claim[];
  timeline: TimelineEvent[];
}

export function ClaimsTimelinePane({ claims, timeline }: ClaimsTimelinePaneProps) {
  return (
    <section className="flex flex-col rounded-lg border border-slate-800 bg-slate-900/75 p-4">
      <div className="mb-3 flex items-center justify-between border-b border-slate-800 pb-2.5">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">
            2. Extracted Claims &amp; Timeline ({claims.length})
          </h2>
          <p className="text-[11px] text-slate-400">
            Model confidence is separated from deterministic verification status
          </p>
        </div>
      </div>

      <div className="max-h-[420px] space-y-2.5 overflow-y-auto pr-1">
        {claims.length === 0 ? (
          <p className="text-xs text-slate-400">
            No claims extracted yet. Click &quot;Run Gemini Extraction&quot; in Pane 1.
          </p>
        ) : (
          claims.map((c) => (
            <div
              key={c.id}
              className="rounded border border-slate-800 bg-slate-950/70 p-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-semibold text-sky-300">
                  {c.subject}.{c.predicate}
                </span>
                <div className="flex flex-wrap items-center gap-1.5">
                  <StatusBadge status={c.verification_status} />
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                    {c.claim_nature}
                  </span>
                  {c.model_confidence !== null && (
                    <span className="font-mono text-[10px] text-slate-400">
                      conf:{c.model_confidence.toFixed(2)}
                    </span>
                  )}
                </div>
              </div>
              <p className="mt-1.5 text-slate-100">
                {typeof c.value === "object" && c.value !== null && "text" in c.value
                  ? String((c.value as { text: unknown }).text)
                  : JSON.stringify(c.value)}
              </p>
              {c.sources.map((s) => (
                <div
                  key={s.id}
                  className="mt-2 border-l-2 border-slate-700 pl-2 text-[11px] text-slate-400"
                >
                  &ldquo;{s.excerpt || "(binary/media span)"}&rdquo;
                  <span className="ml-2 font-mono text-[10px] text-slate-500">
                    {JSON.stringify(s.source_location)}
                  </span>
                </div>
              ))}
            </div>
          ))
        )}

        {timeline.length > 0 && (
          <div className="border-t border-slate-800 pt-2.5">
            <p className="mb-1.5 text-[11px] font-semibold uppercase text-slate-400">
              Chronological Timeline ({timeline.length})
            </p>
            <div className="space-y-1">
              {timeline.map((ev) => (
                <div key={ev.id} className="flex items-center justify-between text-[11px]">
                  <span className="truncate text-slate-300">{ev.title}</span>
                  <span className="font-mono text-[10px] text-slate-500">
                    {ev.event_time ? new Date(ev.event_time).toLocaleString() : "no-ts"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
