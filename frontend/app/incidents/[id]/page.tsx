"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import React, { useCallback, useEffect, useState } from "react";

import { useActor } from "@/components/auth/RoleProvider";
import { ActionCenterPane } from "@/components/incident/ActionCenterPane";
import { ClaimsTimelinePane } from "@/components/incident/ClaimsTimelinePane";
import { EvidenceLockerPane } from "@/components/incident/EvidenceLockerPane";
import { QrHandoffModal } from "@/components/incident/QrHandoffModal";
import { VerificationPane } from "@/components/incident/VerificationPane";
import { OpsShell } from "@/components/layout/OpsShell";
import {
  ActionProposal,
  apiRequest,
  Claim,
  EvidenceAsset,
  Incident,
  QRTokenIssue,
  TimelineEvent,
  VerificationBundle,
} from "@/lib/api";

export default function IncidentWorkspacePage() {
  const params = useParams<{ id: string }>();
  const incidentId = params.id;
  const { actor } = useActor();

  const [incident, setIncident] = useState<Incident | null>(null);
  const [assets, setAssets] = useState<EvidenceAsset[]>([]);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [bundle, setBundle] = useState<VerificationBundle | null>(null);
  const [actions, setActions] = useState<ActionProposal[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [gapAnswers, setGapAnswers] = useState<Record<string, string>>({});
  const [rationales, setRationales] = useState<Record<string, string>>({});
  const [qrModal, setQrModal] = useState<QRTokenIssue | null>(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [inc, evs, cls, tml, ver, acts] = await Promise.all([
        apiRequest<Incident>(`/incidents/${incidentId}`, {}, actor),
        apiRequest<EvidenceAsset[]>(`/incidents/${incidentId}/evidence`, {}, actor),
        apiRequest<Claim[]>(`/incidents/${incidentId}/claims`, {}, actor),
        apiRequest<TimelineEvent[]>(`/incidents/${incidentId}/timeline`, {}, actor),
        apiRequest<VerificationBundle>(`/incidents/${incidentId}/verifications`, {}, actor),
        apiRequest<ActionProposal[]>(`/incidents/${incidentId}/actions`, {}, actor),
      ]);
      setIncident(inc);
      setAssets(evs);
      setClaims(cls);
      setTimeline(tml);
      setBundle(ver);
      setActions(acts);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspace");
    } finally {
      setLoading(false);
    }
  }, [incidentId, actor]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void loadWorkspace();
    }, 0);
    return () => clearTimeout(timer);
  }, [loadWorkspace]);

  const runAction = async (label: string, fn: () => Promise<void>) => {
    setBusy(label);
    setError(null);
    setNotice(null);
    try {
      await fn();
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : `${label} failed`);
    } finally {
      setBusy(null);
    }
  };

  const handleUploadMore = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await runAction("Uploading evidence", async () => {
      const fd = new FormData();
      fd.append("file", file);
      await apiRequest(`/incidents/${incidentId}/evidence`, { method: "POST", body: fd }, actor);
      setNotice(`Uploaded ${file.name}. Run Gemini Extraction to extract claims.`);
    });
    e.target.value = "";
  };

  const handleExtract = () =>
    runAction("Running Gemini Extraction", async () => {
      await apiRequest(`/incidents/${incidentId}/extract`, { method: "POST" }, actor);
      setNotice("Gemini extraction completed. Run Deterministic Verification to evaluate rules.");
    });

  const handleVerify = () =>
    runAction("Running Deterministic Verification", async () => {
      await apiRequest(`/incidents/${incidentId}/verify`, { method: "POST" }, actor);
      setNotice("Deterministic verification rules re-evaluated.");
    });

  const handleResolveGap = (gapId: string) => {
    const val = (gapAnswers[gapId] || "").trim();
    if (!val) return;
    return runAction("Resolving information gap", async () => {
      await apiRequest(
        `/incidents/${incidentId}/gaps/${gapId}/resolve`,
        { method: "POST", body: JSON.stringify({ value_text: val }) },
        actor
      );
      setNotice("Information gap resolved with source-linked operator claim.");
    });
  };

  const handleCompileAction = () =>
    runAction("Compiling action proposal", async () => {
      await apiRequest(
        "/actions/compile",
        { method: "POST", body: JSON.stringify({ incident_id: incidentId }) },
        actor
      );
      setNotice("Action proposal compiled through deterministic gate.");
    });

  const handleDecide = (actionId: string, decision: "approved" | "rejected") => {
    const rationale = (rationales[actionId] || "").trim();
    if (rationale.length < 3) {
      setError("Please enter a human decision rationale (at least 3 characters).");
      return;
    }
    return runAction(`Recording ${decision}`, async () => {
      await apiRequest(
        `/actions/${actionId}/approve`,
        { method: "POST", body: JSON.stringify({ decision, rationale }) },
        actor
      );
      setNotice(`Action ${decision} by ${actor.actorId} (${actor.actorRole}).`);
    });
  };

  const handleAcknowledge = (actionId: string) =>
    runAction("Acknowledging action", async () => {
      await apiRequest(
        `/actions/${actionId}/acknowledge`,
        {
          method: "POST",
          body: JSON.stringify({
            rationale: rationales[actionId]?.trim() || "Acknowledged by authorized responder.",
          }),
        },
        actor
      );
      setNotice("Action acknowledged.");
    });

  const handleIssueQr = (actionId: string) =>
    runAction("Issuing signed QR handoff", async () => {
      const issued = await apiRequest<QRTokenIssue>(
        `/actions/${actionId}/qr-token`,
        {
          method: "POST",
          body: JSON.stringify({
            issued_to_role:
              incident?.domain_id === "healthcare" ? "clinician_reviewer" : "responder",
            ttl_minutes: 15,
          }),
        },
        actor
      );
      setQrModal(issued);
    });

  const handleRevokeQr = async (jti: string) => {
    await runAction("Revoking QR token", async () => {
      await apiRequest(`/handoff/${jti}/revoke`, { method: "POST" }, actor);
      setQrModal(null);
      setNotice(`QR token ${jti} revoked.`);
    });
  };

  return (
    <OpsShell incidentId={incidentId}>
      {loading && !incident ? (
        <p className="text-xs text-slate-400">Loading Intelligence Workspace...</p>
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-4 rounded-lg border border-slate-800 bg-slate-900/80 p-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-semibold uppercase text-sky-300">
                  {incident?.domain_id}
                </span>
                {incident?.is_synthetic_demo && (
                  <span className="rounded border border-amber-800/60 bg-amber-950/40 px-2 py-0.5 text-[10px] font-semibold text-amber-300">
                    SYNTHETIC DEMO
                  </span>
                )}
                <span
                  className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                    bundle?.gate_status === "ready_for_approval"
                      ? "border border-emerald-800 bg-emerald-950/70 text-emerald-300"
                      : "border border-rose-800 bg-rose-950/70 text-rose-300"
                  }`}
                >
                  GATE: {bundle?.gate_status ?? "unknown"}
                </span>
              </div>
              <h1 className="mt-1.5 text-lg font-semibold text-slate-100">{incident?.title}</h1>
              {incident?.description && (
                <p className="mt-1 text-xs text-slate-400">{incident.description}</p>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              <Link
                href={`/incidents/${incidentId}/graph`}
                className="rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500"
              >
                Evidence Graph
              </Link>
              <Link
                href={`/incidents/${incidentId}/simulator`}
                className="rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500"
              >
                Scenario Simulator
              </Link>
              <Link
                href={`/incidents/${incidentId}/audit`}
                className="rounded border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500"
              >
                Audit History
              </Link>
            </div>
          </div>

          {busy && (
            <div
              role="status"
              aria-live="polite"
              className="rounded border border-sky-800 bg-sky-950/50 px-4 py-2 text-xs text-sky-200"
            >
              {busy}...
            </div>
          )}
          {notice && (
            <div
              role="status"
              aria-live="polite"
              className="rounded border border-emerald-800 bg-emerald-950/40 px-4 py-2 text-xs text-emerald-200"
            >
              {notice}
            </div>
          )}
          {error && (
            <div
              role="alert"
              className="rounded border border-rose-800 bg-rose-950/60 px-4 py-2 text-xs text-rose-200"
            >
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            <EvidenceLockerPane
              assets={assets}
              busy={busy !== null}
              onUploadMore={handleUploadMore}
              onExtract={handleExtract}
            />
            <ClaimsTimelinePane claims={claims} timeline={timeline} />
            <VerificationPane
              bundle={bundle}
              busy={busy !== null}
              gapAnswers={gapAnswers}
              onGapAnswerChange={(gapId, value) =>
                setGapAnswers((prev) => ({ ...prev, [gapId]: value }))
              }
              onVerify={handleVerify}
              onResolveGap={handleResolveGap}
            />
            <ActionCenterPane
              actions={actions}
              actorRole={actor.actorRole}
              busy={busy !== null}
              rationales={rationales}
              onRationaleChange={(actionId, value) =>
                setRationales((prev) => ({ ...prev, [actionId]: value }))
              }
              onCompileAction={handleCompileAction}
              onDecide={handleDecide}
              onAcknowledge={handleAcknowledge}
              onIssueQr={handleIssueQr}
            />
          </div>
        </>
      )}

      {qrModal && (
        <QrHandoffModal
          qrModal={qrModal}
          onClose={() => setQrModal(null)}
          onRevoke={handleRevokeQr}
        />
      )}
    </OpsShell>
  );
}
