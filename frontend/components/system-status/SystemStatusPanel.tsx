"use client";

import { useEffect, useState } from "react";
import { BackendHealth, fetchBackendHealth, getApiBaseUrl } from "@/lib/api";

interface StatusItemProps {
  label: string;
  available: boolean;
  detail: string;
}

function StatusRow({ label, available, detail }: StatusItemProps) {
  return (
    <div className="flex items-center justify-between border-b border-slate-800 py-3 last:border-b-0">
      <div>
        <p className="text-sm font-medium text-slate-200">{label}</p>
        <p className="text-xs text-slate-400">{detail}</p>
      </div>
      <span
        className={`inline-flex items-center rounded border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide ${
          available
            ? "border-emerald-700/60 bg-emerald-950/60 text-emerald-300"
            : "border-rose-700/60 bg-rose-950/60 text-rose-300"
        }`}
      >
        {available ? "Operational" : "Unavailable"}
      </span>
    </div>
  );
}

export function SystemStatusPanel() {
  const [loading, setLoading] = useState(true);
  const [reachable, setReachable] = useState(false);
  const [health, setHealth] = useState<BackendHealth | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    const result = await fetchBackendHealth();
    setReachable(result.reachable);
    setHealth(result.data);
    setError(result.error);
    setLoading(false);
  };

  useEffect(() => {
    let active = true;
    fetchBackendHealth().then((result) => {
      if (!active) return;
      setReachable(result.reachable);
      setHealth(result.data);
      setError(result.error);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="rounded-lg border border-slate-800 bg-slate-900/80 p-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Live System Status
          </h2>
          <p className="text-xs text-slate-500">
            Source: {getApiBaseUrl()}/health
          </p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          disabled={loading}
          className="rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50"
        >
          {loading ? "Checking..." : "Refresh"}
        </button>
      </div>

      {error && !reachable ? (
        <div className="mb-3 rounded border border-rose-800/70 bg-rose-950/40 px-3 py-2 text-xs text-rose-300">
          Backend unreachable: {error}
        </div>
      ) : null}

      <div>
        <StatusRow
          label="API Connection"
          available={reachable}
          detail={reachable ? `Environment: ${health?.environment ?? "unknown"}` : "No response from FastAPI"}
        />
        <StatusRow
          label="PostgreSQL Database"
          available={Boolean(health?.database_connected)}
          detail={health?.database_connected ? "Connected and passing SELECT 1" : "Unavailable"}
        />
        <StatusRow
          label="Domain Adapter Registry"
          available={Boolean(health?.registered_domains?.length)}
          detail={
            health?.registered_domains?.length
              ? `Registered: ${health.registered_domains.join(", ")}`
              : "No adapters loaded"
          }
        />
        <StatusRow
          label="Gemini Engine Configuration"
          available={Boolean(health?.gemini_configured)}
          detail={
            health?.gemini_configured
              ? `Primary model: ${health.gemini_primary_model}`
              : "GEMINI_API_KEY not configured"
          }
        />
      </div>
    </section>
  );
}
