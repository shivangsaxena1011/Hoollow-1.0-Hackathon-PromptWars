"use client";

import { QRCodeSVG } from "qrcode.react";
import React from "react";

import { QRTokenIssue } from "@/lib/api";

interface QrHandoffModalProps {
  qrModal: QRTokenIssue;
  onClose: () => void;
  onRevoke: (jti: string) => void;
}

export function QrHandoffModal({ qrModal, onClose, onRevoke }: QrHandoffModalProps) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="qr-modal-title"
      onKeyDown={(e) => {
        if (e.key === "Escape") onClose();
      }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
    >
      <div className="w-full max-w-md space-y-4 rounded-lg border border-slate-700 bg-slate-900 p-5">
        <div className="flex items-center justify-between">
          <h3 id="qr-modal-title" className="text-sm font-semibold text-slate-100">
            Signed QR Handoff Packet
          </h3>
          <button
            type="button"
            aria-label="Close QR handoff dialog"
            onClick={onClose}
            className="text-xs text-slate-400 hover:text-white"
          >
            Close
          </button>
        </div>
        <div className="flex justify-center rounded bg-white p-4">
          <QRCodeSVG value={qrModal.token} size={180} />
        </div>
        <div className="space-y-1 text-[11px] text-slate-300">
          <p>
            <span className="text-slate-400">Target Role:</span>{" "}
            <span className="font-mono">{qrModal.issued_to_role}</span>
          </p>
          <p>
            <span className="text-slate-400">Expires:</span>{" "}
            {new Date(qrModal.expires_at).toLocaleString()}
          </p>
          <p className="break-all font-mono text-[10px] text-slate-400">{qrModal.token}</p>
        </div>
        <div className="flex justify-between gap-2">
          <button
            type="button"
            onClick={() => navigator.clipboard?.writeText(qrModal.token)}
            className="rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500"
          >
            Copy Token
          </button>
          <button
            type="button"
            onClick={() => onRevoke(qrModal.jti)}
            className="rounded bg-rose-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-600"
          >
            Revoke Token
          </button>
        </div>
      </div>
    </div>
  );
}
