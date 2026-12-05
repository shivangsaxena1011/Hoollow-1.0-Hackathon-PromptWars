"use client";

import React from "react";

import { EvidenceAsset } from "@/lib/api";

interface EvidenceLockerPaneProps {
  assets: EvidenceAsset[];
  busy: boolean;
  onUploadMore: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onExtract: () => void;
}

export function EvidenceLockerPane({
  assets,
  busy,
  onUploadMore,
  onExtract,
}: EvidenceLockerPaneProps) {
  return (
    <section className="flex flex-col rounded-lg border border-slate-800 bg-slate-900/75 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2.5">
        <div>
          <h2 className="text-sm font-semibold text-slate-100">
            1. Raw Evidence Locker ({assets.length})
          </h2>
          <p className="text-[11px] text-slate-400">
            Immutable SHA-256 hashed source files &amp; scan status
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="cursor-pointer rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] text-slate-200 hover:border-sky-500">
            + Upload File
            <input type="file" className="hidden" onChange={onUploadMore} />
          </label>
          <button
            type="button"
            disabled={busy}
            onClick={onExtract}
            className="rounded bg-sky-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
          >
            Run Gemini Extraction
          </button>
        </div>
      </div>

      <div className="space-y-2.5">
        {assets.length === 0 ? (
          <p className="text-xs text-slate-400">No evidence assets uploaded yet.</p>
        ) : (
          assets.map((a) => (
            <div
              key={a.id}
              className="rounded border border-slate-800 bg-slate-950/70 p-3 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium text-slate-100">{a.original_filename}</span>
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                  {a.processing_status}
                </span>
              </div>
              <div className="mt-1 flex flex-wrap gap-3 font-mono text-[10px] text-slate-400">
                <span>{a.detected_mime_type}</span>
                <span>{a.byte_size} B</span>
                <span>sha256:{a.sha256.slice(0, 12)}</span>
                <span>scan:{a.scan_status}</span>
              </div>
              {a.extracted_text_cache && typeof a.extracted_text_cache.text === "string" && (
                <p className="mt-2 rounded bg-slate-900 p-2 text-[11px] text-slate-300">
                  {a.extracted_text_cache.text}
                </p>
              )}
            </div>
          ))
        )}
      </div>
    </section>
  );
}
