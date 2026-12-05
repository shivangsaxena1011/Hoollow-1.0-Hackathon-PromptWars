"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { QRCodeSVG } from "qrcode.react";
import React, { useCallback, useEffect, useState } from "react";

import { useActor } from "@/components/auth/RoleProvider";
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
                      ? "bg-emerald-950/70 text-emerald-300 border border-emerald-800"
                      : "bg-rose-950/70 text-rose-300 border border-rose-800"
                  }`}
                >
                  GATE: {bundle?.gate_status ?? "unknown"}
                </span>
              </div>
              <h2 className="mt-1.5 text-lg font-semibold text-slate-100">{incident?.title}</h2>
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

          {/* 4-Pane Intelligence Workspace Grid */}
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
            {/* PANE 1: Raw Evidence Locker */}
            <section className="flex flex-col rounded-lg border border-slate-800 bg-slate-900/75 p-4">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2.5">
                <div>
                  <h3 className="text-sm font-semibold text-slate-100">
                    1. Raw Evidence Locker ({assets.length})
                  </h3>
                  <p className="text-[11px] text-slate-400">
                    Immutable SHA-256 hashed source files & scan status
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <label className="cursor-pointer rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] text-slate-200 hover:border-sky-500">
                    + Upload File
                    <input type="file" className="hidden" onChange={handleUploadMore} />
                  </label>
                  <button
                    type="button"
                    disabled={busy !== null}
                    onClick={handleExtract}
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

            {/* PANE 2: Timeline & Claims */}
            <section className="flex flex-col rounded-lg border border-slate-800 bg-slate-900/75 p-4">
              <div className="mb-3 flex items-center justify-between border-b border-slate-800 pb-2.5">
                <div>
                  <h3 className="text-sm font-semibold text-slate-100">
                    2. Extracted Claims & Timeline ({claims.length})
                  </h3>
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

            {/* PANE 3: Verification, Conflicts & Information Gaps */}
            <section className="flex flex-col rounded-lg border border-slate-800 bg-slate-900/75 p-4">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2.5">
                <div>
                  <h3 className="text-sm font-semibold text-slate-100">
                    3. Verification Rules & Information Gaps
                  </h3>
                  <p className="text-[11px] text-slate-400">
                    Deterministic evaluation — conflicts preserved, never silently picked
                  </p>
                </div>
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={handleVerify}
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
                                onChange={(e) =>
                                  setGapAnswers((prev) => ({ ...prev, [g.id]: e.target.value }))
                                }
                                placeholder={`Provide ${g.field_key}...`}
                                className="flex-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                              />
                              <button
                                type="button"
                                disabled={busy !== null}
                                onClick={() => handleResolveGap(g.id)}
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

            {/* PANE 4: Action Center & QR Handoff */}
            <section className="flex flex-col rounded-lg border border-slate-800 bg-slate-900/75 p-4">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2.5">
                <div>
                  <h3 className="text-sm font-semibold text-slate-100">
                    4. Action Center & Human Approval ({actions.length})
                  </h3>
                  <p className="text-[11px] text-slate-400">
                    Active role: <span className="font-mono text-sky-300">{actor.actorRole}</span>
                  </p>
                </div>
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={handleCompileAction}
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
                          onChange={(e) =>
                            setRationales((prev) => ({ ...prev, [act.id]: e.target.value }))
                          }
                          placeholder="Human decision rationale (required to approve/reject)..."
                          className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
                        />
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            disabled={busy !== null}
                            onClick={() => handleDecide(act.id, "approved")}
                            className="rounded bg-emerald-600 px-3 py-1 text-[11px] font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            disabled={busy !== null}
                            onClick={() => handleDecide(act.id, "rejected")}
                            className="rounded bg-rose-700 px-3 py-1 text-[11px] font-semibold text-white hover:bg-rose-600 disabled:opacity-50"
                          >
                            Reject
                          </button>
                          <button
                            type="button"
                            disabled={busy !== null}
                            onClick={() => handleAcknowledge(act.id)}
                            className="rounded border border-slate-700 bg-slate-800 px-3 py-1 text-[11px] text-slate-200 hover:border-sky-500 disabled:opacity-50"
                          >
                            Acknowledge
                          </button>
                          <button
                            type="button"
                            disabled={busy !== null}
                            onClick={() => handleIssueQr(act.id)}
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
          </div>
        </>
      )}

      {qrModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="qr-modal-title"
          onKeyDown={(e) => {
            if (e.key === "Escape") setQrModal(null);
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
                onClick={() => setQrModal(null)}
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
                onClick={() => handleRevokeQr(qrModal.jti)}
                className="rounded bg-rose-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-600"
              >
                Revoke Token
              </button>
            </div>
          </div>
        </div>
      )}
    </OpsShell>
  );
}

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    pass: "border-emerald-800 bg-emerald-950/60 text-emerald-300",
    verified: "border-emerald-800 bg-emerald-950/60 text-emerald-300",
    ready_for_approval: "border-emerald-800 bg-emerald-950/60 text-emerald-300",
    approved: "border-emerald-700 bg-emerald-900/60 text-emerald-200",
    acknowledged: "border-sky-700 bg-sky-900/60 text-sky-200",
    warning: "border-amber-800 bg-amber-950/60 text-amber-300",
    stale: "border-amber-800 bg-amber-950/60 text-amber-300",
    superseded: "border-slate-700 bg-slate-800 text-slate-400",
    conflict: "border-rose-800 bg-rose-950/60 text-rose-300",
    conflicted: "border-rose-800 bg-rose-950/60 text-rose-300",
    safety_concern: "border-rose-700 bg-rose-950/80 text-rose-200",
    blocked: "border-rose-800 bg-rose-950/60 text-rose-300",
    rejected: "border-rose-800 bg-rose-950/60 text-rose-300",
  };
  return (
    <span
      className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
        styles[status] || "border-slate-700 bg-slate-800 text-slate-300"
      }`}
    >
      {status}
    </span>
  );
}
