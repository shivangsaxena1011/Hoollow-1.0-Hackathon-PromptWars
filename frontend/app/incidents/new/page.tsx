"use client";

import { useRouter } from "next/navigation";
import React, { useState } from "react";

import { useActor } from "@/components/auth/RoleProvider";
import { OpsShell } from "@/components/layout/OpsShell";
import { apiRequest, Incident } from "@/lib/api";

export default function NewIncidentPage() {
  const router = useRouter();
  const { actor } = useActor();
  const [domainId, setDomainId] = useState("civic");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [textEvidence, setTextEvidence] = useState("");
  const [files, setFiles] = useState<FileList | null>(null);
  const [capturedAt, setCapturedAt] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (title.trim().length < 3) {
      setError("Title must be at least 3 characters.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const incident = await apiRequest<Incident>(
        "/incidents",
        {
          method: "POST",
          body: JSON.stringify({
            domain_id: domainId,
            title: title.trim(),
            description: description.trim() || null,
            is_synthetic_demo: false,
          }),
        },
        actor
      );

      const uploadFile = async (file: File) => {
        const fd = new FormData();
        fd.append("file", file);
        if (capturedAt) {
          fd.append("captured_at", new Date(capturedAt).toISOString());
        }
        await apiRequest(`/incidents/${incident.id}/evidence`, { method: "POST", body: fd }, actor);
      };

      if (textEvidence.trim()) {
        const blob = new Blob([textEvidence.trim()], { type: "text/plain" });
        const txtFile = new File([blob], "citizen_statement.txt", { type: "text/plain" });
        await uploadFile(txtFile);
      }

      if (files) {
        for (let i = 0; i < files.length; i += 1) {
          await uploadFile(files[i]);
        }
      }

      router.push(`/incidents/${incident.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create incident");
      setSubmitting(false);
    }
  };

  return (
    <OpsShell>
      <div className="max-w-2xl space-y-5">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">New Incident Intake</h1>
          <p className="text-xs text-slate-400">
            Submit unstructured field reports (text, voice audio, images, or PDFs) into the
            Evidence-to-Action Compiler.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded border border-rose-800 bg-rose-950/60 px-4 py-3 text-xs text-rose-200"
          >
            {error}
          </div>
        )}

        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-lg border border-slate-800 bg-slate-900/80 p-5"
        >
          <div>
            <label htmlFor="domain-select" className="mb-1.5 block text-xs font-medium text-slate-300">
              Domain Adapter
            </label>
            <select
              id="domain-select"
              value={domainId}
              onChange={(e) => setDomainId(e.target.value)}
              className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-sky-500 focus:outline-none"
            >
              <option value="civic">Civic Infrastructure (Municipal Work Order)</option>
              <option value="disaster">Disaster Response (Coordination Brief)</option>
              <option value="healthcare">Healthcare Handoff (Clinical SBAR)</option>
            </select>
          </div>

          <div>
            <label htmlFor="incident-title" className="mb-1.5 block text-xs font-medium text-slate-300">
              Incident Title
            </label>
            <input
              id="incident-title"
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Broken water main flooding Sector 4 intersection"
              className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:border-sky-500 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="incident-description" className="mb-1.5 block text-xs font-medium text-slate-300">
              Operational Summary (Optional)
            </label>
            <textarea
              id="incident-description"
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Brief context for responders..."
              className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:border-sky-500 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="text-evidence" className="mb-1.5 block text-xs font-medium text-slate-300">
              Unstructured Text Evidence (Optional — creates SHA-256 hashed .txt asset)
            </label>
            <textarea
              id="text-evidence"
              rows={4}
              value={textEvidence}
              onChange={(e) => setTextEvidence(e.target.value)}
              placeholder="Paste Hindi/English voice transcript, SMS message, or witness report..."
              className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-600 focus:border-sky-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="file-upload" className="mb-1.5 block text-xs font-medium text-slate-300">
                Attach Media / PDFs (Audio, Image, PDF, TXT)
              </label>
              <input
                id="file-upload"
                type="file"
                multiple
                onChange={(e) => setFiles(e.target.files)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-300 file:mr-3 file:rounded file:border-0 file:bg-slate-800 file:px-2.5 file:py-1 file:text-xs file:text-slate-200"
              />
            </div>
            <div>
              <label htmlFor="captured-at" className="mb-1.5 block text-xs font-medium text-slate-300">
                Source Capture Time (Optional)
              </label>
              <input
                id="captured-at"
                type="datetime-local"
                value={capturedAt}
                onChange={(e) => setCapturedAt(e.target.value)}
                className="w-full rounded border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="pt-2">
            <button
              type="submit"
              disabled={submitting}
              className="rounded bg-sky-600 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
            >
              {submitting ? "Creating & Hashing Evidence..." : "Create Incident & Open Workspace"}
            </button>
          </div>
        </form>
      </div>
    </OpsShell>
  );
}
