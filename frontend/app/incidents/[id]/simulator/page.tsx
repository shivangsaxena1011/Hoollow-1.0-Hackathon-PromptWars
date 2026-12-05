"use client";

import { useParams } from "next/navigation";
import React, { useCallback, useEffect, useState } from "react";

import { useActor } from "@/components/auth/RoleProvider";
import { OpsShell } from "@/components/layout/OpsShell";
import {
  apiRequest,
  SimulationAssumptionInput,
  SimulationRecord,
  VerificationBundle,
} from "@/lib/api";

export default function ScenarioSimulatorPage() {
  const params = useParams<{ id: string }>();
  const incidentId = params.id;
  const { actor } = useActor();

  const [bundle, setBundle] = useState<VerificationBundle | null>(null);
  const [history, setHistory] = useState<SimulationRecord[]>([]);
  const [assumptionType, setAssumptionType] =
    useState<SimulationAssumptionInput["assumption_type"]>("assume_gap_filled");
  const [subject, setSubject] = useState("incident");
  const [predicate, setPredicate] = useState("located_at");
  const [valueText, setValueText] = useState("Sector 4 Main Road, Ward 12");
  const [rationale, setRationale] = useState("Hypothetical field confirmation");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [ver, sims] = await Promise.all([
        apiRequest<VerificationBundle>(`/incidents/${incidentId}/verifications`, {}, actor),
        apiRequest<SimulationRecord[]>(`/incidents/${incidentId}/simulations`, {}, actor),
      ]);
      setBundle(ver);
      setHistory(sims);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load simulator state");
    }
  }, [incidentId, actor]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadData();
    }, 0);
    return () => clearTimeout(timer);
  }, [loadData]);

  const handleRunSimulation = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      await apiRequest<SimulationRecord>(
        "/simulations",
        {
          method: "POST",
          body: JSON.stringify({
            incident_id: incidentId,
            assumptions: [
              {
                assumption_id: `a-${Date.now()}`,
                assumption_type: assumptionType,
                subject: subject.trim(),
                predicate: predicate.trim(),
                value: { text: valueText.trim(), authority: "responder" },
                rationale: rationale.trim(),
              },
            ],
          }),
        },
        actor
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setRunning(false);
    }
  };

  const latest = history[0] || null;

  return (
    <OpsShell incidentId={incidentId}>
      <div className="space-y-5">
        <div className="rounded-lg border border-amber-800/60 bg-amber-950/30 p-4">
          <h1 className="text-lg font-semibold text-slate-100">Counterfactual Crisis Simulator</h1>
          <p className="mt-1 text-xs font-semibold uppercase tracking-wide text-amber-300">
            ISOLATED COUNTERFACTUAL SNAPSHOT
          </p>
          <p className="mt-1 text-xs text-slate-300">
            Simulations execute on deep-copied in-memory claim snapshots. Original evidence, claims,
            verification records, and approval gates are NEVER mutated.
          </p>
        </div>

        {error && (
          <div className="rounded border border-rose-800 bg-rose-950/60 px-4 py-2 text-xs text-rose-200">
            {error}
          </div>
        )}

        <form
          onSubmit={handleRunSimulation}
          className="space-y-4 rounded-lg border border-slate-800 bg-slate-900/80 p-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-slate-100">
              Hypothetical Assumption Builder
            </h2>
            {bundle && bundle.gaps.some((g) => !g.resolved) && (
              <div className="flex flex-wrap gap-1.5">
                {bundle.gaps
                  .filter((g) => !g.resolved)
                  .map((g) => (
                    <button
                      key={g.id}
                      type="button"
                      onClick={() => {
                        setAssumptionType("assume_gap_filled");
                        setSubject(g.subject);
                        setPredicate(g.predicate);
                        setValueText(`Simulated ${g.field_key}`);
                      }}
                      className="rounded border border-amber-700/60 bg-amber-950/40 px-2 py-0.5 text-[11px] text-amber-200 hover:bg-amber-900/50"
                    >
                      Prefill Gap: {g.field_key}
                    </button>
                  ))}
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div>
              <label className="mb-1 block text-[11px] text-slate-400">Assumption Type</label>
              <select
                value={assumptionType}
                onChange={(e) =>
                  setAssumptionType(e.target.value as SimulationAssumptionInput["assumption_type"])
                }
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
              >
                <option value="assume_gap_filled">Assume Gap Filled</option>
                <option value="resolve_conflict">Resolve Conflict</option>
                <option value="add_claim">Add Hypothetical Claim</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-400">Subject</label>
              <input
                type="text"
                required
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-400">Predicate</label>
              <input
                type="text"
                required
                value={predicate}
                onChange={(e) => setPredicate(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-400">Hypothetical Value</label>
              <input
                type="text"
                required
                value={valueText}
                onChange={(e) => setValueText(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <input
              type="text"
              value={rationale}
              onChange={(e) => setRationale(e.target.value)}
              placeholder="Simulation rationale..."
              className="flex-1 rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100"
            />
            <button
              type="submit"
              disabled={running}
              className="rounded bg-sky-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
            >
              {running ? "Simulating..." : "Run 4-Layer Simulation"}
            </button>
          </div>
        </form>

        {latest && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <LayerCard
              title="Layer 1: Verified Baseline Facts"
              badge={`${latest.verified_facts.length} claims`}
            >
              <pre className="max-h-56 overflow-auto text-[11px] text-slate-300">
                {JSON.stringify(latest.verified_facts, null, 2)}
              </pre>
            </LayerCard>

            <LayerCard
              title="Layer 2: Hypothetical Assumptions"
              badge="HYPOTHETICAL_UNVERIFIED"
            >
              <pre className="max-h-56 overflow-auto text-[11px] text-amber-200">
                {JSON.stringify(latest.hypothetical_assumptions, null, 2)}
              </pre>
            </LayerCard>

            <LayerCard
              title="Layer 3: Rule-Derived Results"
              badge={`${latest.rule_derived_results.length} rules`}
            >
              <pre className="max-h-56 overflow-auto text-[11px] text-slate-300">
                {JSON.stringify(latest.rule_derived_results, null, 2)}
              </pre>
            </LayerCard>

            <LayerCard
              title="Layer 4: Action Eligibility Delta"
              badge={
                latest.action_eligibility_delta.gate_changed ? "GATE CHANGED" : "UNCHANGED"
              }
            >
              <div className="space-y-2 text-xs">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-rose-300">
                    Before: {latest.action_eligibility_delta.before_gate_status}
                  </span>
                  <span className="text-slate-500">-&gt;</span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-emerald-300">
                    After: {latest.action_eligibility_delta.after_gate_status}
                  </span>
                </div>
                <p className="text-[11px] text-slate-400">
                  Open gaps: {latest.action_eligibility_delta.unresolved_gaps_before} -&gt;{" "}
                  {latest.action_eligibility_delta.unresolved_gaps_after}
                </p>
                {latest.action_eligibility_delta.resolved_blockers.length > 0 && (
                  <div className="rounded border border-emerald-800/60 bg-emerald-950/30 p-2 text-[11px] text-emerald-200">
                    <p className="font-semibold">Resolved Blockers:</p>
                    <ul className="list-disc pl-4">
                      {latest.action_eligibility_delta.resolved_blockers.map((b, i) => (
                        <li key={i}>{b}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </LayerCard>
          </div>
        )}
      </div>
    </OpsShell>
  );
}

function LayerCard({
  title,
  badge,
  children,
}: {
  title: string;
  badge: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-lg border border-slate-800 bg-slate-900/80 p-4">
      <div className="mb-2 flex items-center justify-between border-b border-slate-800 pb-2">
        <h3 className="text-xs font-semibold text-slate-100">{title}</h3>
        <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-mono text-sky-300">
          {badge}
        </span>
      </div>
      {children}
    </section>
  );
}
