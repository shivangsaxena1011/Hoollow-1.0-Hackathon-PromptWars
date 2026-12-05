"use client";

import React, { useState } from "react";

import { useActor } from "@/components/auth/RoleProvider";
import { OpsShell } from "@/components/layout/OpsShell";
import { apiRequest, QRTokenRedeem } from "@/lib/api";

export default function HandoffRedeemPage() {
  const { actor } = useActor();
  const [token, setToken] = useState("");
  const [result, setResult] = useState<QRTokenRedeem | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleRedeem = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await apiRequest<QRTokenRedeem>(
        "/handoff/redeem",
        {
          method: "POST",
          body: JSON.stringify({ token: token.trim() }),
        },
        actor
      );
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to redeem token");
    } finally {
      setLoading(false);
    }
  };

  return (
    <OpsShell>
      <div className="max-w-2xl space-y-5">
        <div>
          <h2 className="text-xl font-semibold text-slate-100">QR Handoff Verification</h2>
          <p className="text-xs text-slate-400">
            Redeem an HMAC-SHA256 signed one-time handoff token as an authorized{" "}
            <span className="font-mono text-slate-200">responder</span> or{" "}
            <span className="font-mono text-slate-200">clinician_reviewer</span>. Active role:{" "}
            <span className="font-mono text-sky-300">{actor.actorRole}</span>.
          </p>
        </div>

        <form
          onSubmit={handleRedeem}
          className="space-y-3 rounded-lg border border-slate-800 bg-slate-900/80 p-5"
        >
          <label className="block text-xs font-medium text-slate-300">
            Signed Handoff Token
          </label>
          <textarea
            rows={3}
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Paste signed QR token..."
            className="w-full rounded border border-slate-700 bg-slate-950 p-3 font-mono text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading}
            className="rounded bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
          >
            {loading ? "Verifying Signature & RBAC..." : "Redeem Handoff Packet"}
          </button>
        </form>

        {error && (
          <div className="rounded border border-rose-800 bg-rose-950/60 px-4 py-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {result && (
          <div className="space-y-3 rounded-lg border border-emerald-800/70 bg-emerald-950/20 p-5">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-emerald-300">
                Handoff Token Verified & Redeemed
              </h3>
              <span className="font-mono text-[11px] text-slate-400">jti: {result.jti}</span>
            </div>
            <p className="text-xs text-slate-300">
              Redeemed by <span className="font-mono">{result.redeemed_by}</span> at{" "}
              {new Date(result.redeemed_at).toLocaleString()}
            </p>
            <pre className="overflow-x-auto rounded border border-slate-800 bg-slate-950 p-3 text-xs text-slate-200">
              {JSON.stringify(result.action.payload, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </OpsShell>
  );
}
