"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useCallback, useEffect, useState } from "react";

import { useActor } from "@/components/auth/RoleProvider";
import { OpsShell } from "@/components/layout/OpsShell";
import { SystemStatusPanel } from "@/components/system-status/SystemStatusPanel";
import { apiRequest, Incident, OverviewData } from "@/lib/api";

export default function OverviewPage() {
  const router = useRouter();
  const { actor } = useActor();
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, incList] = await Promise.all([
        apiRequest<OverviewData>("/overview", {}, actor),
        apiRequest<Incident[]>("/incidents", {}, actor),
      ]);
      setOverview(ov);
      setIncidents(incList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview");
    } finally {
      setLoading(false);
    }
  }, [actor]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadData();
    }, 0);
    return () => clearTimeout(timer);
  }, [loadData]);

  const handleSeedDemo = async (scenario: "civic" | "disaster" | "healthcare") => {
    setSeeding(scenario);
    setError(null);
    try {
      const created = await apiRequest<Incident>(
        `/demo/seed/${scenario}`,
        { method: "POST" },
        actor
      );
      router.push(`/incidents/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo seeding failed");
      setSeeding(null);
    }
  };

  return (
    <OpsShell>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-100">Operations Overview</h2>
          <p className="text-xs text-slate-400">
            Real-time database state across Civic, Disaster, and Healthcare evidence pipelines.
          </p>
        </div>
        <Link
          href="/incidents/new"
          className="rounded bg-sky-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sky-500"
        >
          + New Incident Intake
        </Link>
      </div>

      {error && (
        <div className="rounded border border-rose-800 bg-rose-950/60 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <MetricCard label="Total Incidents" value={overview?.total_incidents ?? "—"} />
        <MetricCard label="Open Incidents" value={overview?.open_incidents ?? "—"} />
        <MetricCard
          label="Conflicted Claims"
          value={overview?.conflicted_claims ?? "—"}
          highlight={(overview?.conflicted_claims ?? 0) > 0 ? "amber" : undefined}
        />
        <MetricCard
          label="Unresolved Gaps"
          value={overview?.unresolved_gaps ?? "—"}
          highlight={(overview?.unresolved_gaps ?? 0) > 0 ? "amber" : undefined}
        />
        <MetricCard
          label="Pending Approvals"
          value={overview?.pending_approvals ?? "—"}
          highlight={(overview?.pending_approvals ?? 0) > 0 ? "sky" : undefined}
        />
        <MetricCard
          label="Audit Hash Chain"
          value={overview ? (overview.audit_chain_valid ? "VALID" : "BROKEN") : "—"}
          highlight={
            overview ? (overview.audit_chain_valid ? "emerald" : "rose") : undefined
          }
        />
      </section>

      <section className="rounded-lg border border-slate-800 bg-slate-900/80 p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Synthetic Demonstration Scenarios
            </h3>
            <p className="text-xs text-slate-400">
              Explicitly labeled synthetic datasets exercising the real EAC engine and adapters.
            </p>
          </div>
          <span className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-300">
            SYNTHETIC DEMO DATA
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <button
            type="button"
            disabled={seeding !== null}
            onClick={() => handleSeedDemo("civic")}
            className="rounded border border-slate-700 bg-slate-800/70 p-3.5 text-left transition hover:border-sky-500/70 hover:bg-slate-800 disabled:opacity-50"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-sky-300">CIVIC</span>
              <span className="text-[10px] text-slate-400">
                {seeding === "civic" ? "Seeding..." : "Launch ->"}
              </span>
            </div>
            <p className="mt-1 text-sm font-medium text-slate-100">Water Pipeline Rupture</p>
            <p className="mt-1 text-[11px] text-slate-400">
              Missing critical location gap, transient pressure supersession, gap resolution & QR handoff.
            </p>
          </button>

          <button
            type="button"
            disabled={seeding !== null}
            onClick={() => handleSeedDemo("disaster")}
            className="rounded border border-slate-700 bg-slate-800/70 p-3.5 text-left transition hover:border-amber-500/70 hover:bg-slate-800 disabled:opacity-50"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-amber-300">DISASTER</span>
              <span className="text-[10px] text-slate-400">
                {seeding === "disaster" ? "Seeding..." : "Launch ->"}
              </span>
            </div>
            <p className="mt-1 text-sm font-medium text-slate-100">Flash Flood & Bridge Conflict</p>
            <p className="mt-1 text-[11px] text-slate-400">
              Contradictory bridge status preservation, stale shelter telemetry (&gt;6h TTL), entrapment trigger.
            </p>
          </button>

          <button
            type="button"
            disabled={seeding !== null}
            onClick={() => handleSeedDemo("healthcare")}
            className="rounded border border-slate-700 bg-slate-800/70 p-3.5 text-left transition hover:border-rose-500/70 hover:bg-slate-800 disabled:opacity-50"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-rose-300">HEALTHCARE</span>
              <span className="text-[10px] text-slate-400">
                {seeding === "healthcare" ? "Seeding..." : "Launch ->"}
              </span>
            </div>
            <p className="mt-1 text-sm font-medium text-slate-100">Penicillin + Amoxicillin Safety</p>
            <p className="mt-1 text-[11px] text-slate-400">
              Clinical cross-reactivity trigger (RULE-SAFE-01) gating SBAR handoff for clinician review.
            </p>
          </button>
        </div>
      </section>

      <section className="rounded-lg border border-slate-800 bg-slate-900/80 p-5">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-100">Incidents in Database</h3>
          <button
            type="button"
            onClick={loadData}
            className="rounded border border-slate-700 px-2.5 py-1 text-[11px] text-slate-300 hover:bg-slate-800"
          >
            Refresh
          </button>
        </div>

        {loading ? (
          <p className="text-xs text-slate-400">Loading incidents...</p>
        ) : incidents.length === 0 ? (
          <p className="text-xs text-slate-400">
            No incidents yet. Create a new incident or launch one of the synthetic demos above.
          </p>
        ) : (
          <div className="divide-y divide-slate-800">
            {incidents.map((inc) => (
              <div
                key={inc.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold uppercase text-sky-300">
                      {inc.domain_id}
                    </span>
                    {inc.is_synthetic_demo && (
                      <span className="rounded border border-amber-800/60 bg-amber-950/40 px-1.5 py-0.5 text-[10px] text-amber-300">
                        SYNTHETIC
                      </span>
                    )}
                    <Link
                      href={`/incidents/${inc.id}`}
                      className="truncate text-sm font-medium text-slate-100 hover:text-sky-300"
                    >
                      {inc.title}
                    </Link>
                  </div>
                  {inc.description && (
                    <p className="mt-1 truncate text-xs text-slate-400">{inc.description}</p>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  <Link
                    href={`/incidents/${inc.id}`}
                    className="rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-sky-500"
                  >
                    Open Workspace
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {overview && (
        <section className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
            External Institutional Integrations (Honest Status)
          </p>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            {Object.entries(overview.external_integrations_status).map(([k, v]) => (
              <div
                key={k}
                className="flex items-center justify-between rounded border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs"
              >
                <span className="font-mono text-slate-300">{k}</span>
                <span className="text-[11px] text-amber-300">{v}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      <SystemStatusPanel />
    </OpsShell>
  );
}

function MetricCard({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string | number;
  highlight?: "amber" | "emerald" | "rose" | "sky";
}) {
  const colorMap = {
    amber: "text-amber-300",
    emerald: "text-emerald-300",
    rose: "text-rose-300",
    sky: "text-sky-300",
  };
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/80 p-3.5">
      <p className="text-[11px] uppercase tracking-wide text-slate-400">{label}</p>
      <p
        className={`mt-1 text-lg font-semibold ${
          highlight ? colorMap[highlight] : "text-slate-100"
        }`}
      >
        {value}
      </p>
    </div>
  );
}
