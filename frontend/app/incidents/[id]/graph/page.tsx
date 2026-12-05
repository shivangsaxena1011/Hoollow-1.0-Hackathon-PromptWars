"use client";

import "@xyflow/react/dist/style.css";

import {
  Background,
  Controls,
  Edge,
  MiniMap,
  Node,
  ReactFlow,
} from "@xyflow/react";
import { useParams } from "next/navigation";
import React, { useEffect, useMemo, useState } from "react";

import { useActor } from "@/components/auth/RoleProvider";
import { OpsShell } from "@/components/layout/OpsShell";
import { apiRequest, EvidenceGraph } from "@/lib/api";

const COLUMN_X: Record<string, number> = {
  evidence_asset: 40,
  claim: 320,
  verification: 640,
  action_proposal: 960,
};

export default function EvidenceGraphPage() {
  const params = useParams<{ id: string }>();
  const incidentId = params.id;
  const { actor } = useActor();
  const [graph, setGraph] = useState<EvidenceGraph | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiRequest<EvidenceGraph>(`/incidents/${incidentId}/graph`, {}, actor)
      .then((data) => {
        if (active) setGraph(data);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load graph");
      });
    return () => {
      active = false;
    };
  }, [incidentId, actor]);

  const { nodes, edges } = useMemo(() => {
    if (!graph) return { nodes: [] as Node[], edges: [] as Edge[] };
    const colCounts: Record<string, number> = {};
    const flowNodes: Node[] = graph.nodes.map((n) => {
      const idx = colCounts[n.node_type] ?? 0;
      colCounts[n.node_type] = idx + 1;
      const borderColor =
        n.status === "conflicted" || n.status === "blocked" || n.status === "safety_concern"
          ? "#e11d48"
          : n.status === "warning" || n.status === "stale"
          ? "#d97706"
          : "#0284c7";
      return {
        id: n.id,
        position: { x: COLUMN_X[n.node_type] ?? 100, y: 40 + idx * 95 },
        data: { label: `[${n.node_type.toUpperCase()}]\n${n.label}\n(${n.status})` },
        style: {
          background: "#0f172a",
          color: "#e2e8f0",
          border: `1px solid ${borderColor}`,
          borderRadius: 6,
          fontSize: 11,
          width: 240,
          whiteSpace: "pre-wrap",
        },
      };
    });

    const flowEdges: Edge[] = graph.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.relation,
      animated: e.relation === "contradicts",
      style: {
        stroke: e.relation === "contradicts" ? "#f43f5e" : "#64748b",
      },
      labelStyle: { fill: "#cbd5e1", fontSize: 10 },
    }));
    return { nodes: flowNodes, edges: flowEdges };
  }, [graph]);

  return (
    <OpsShell incidentId={incidentId}>
      <div className="space-y-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-100">Evidence & Provenance Graph</h2>
          <p className="text-xs text-slate-400">
            Interactive lineage from Raw Evidence Assets to Claims, Deterministic Rules, and Action
            Proposals.
          </p>
        </div>

        {error && (
          <div className="rounded border border-rose-800 bg-rose-950/60 px-4 py-2 text-xs text-rose-200">
            {error}
          </div>
        )}

        <div className="h-[600px] w-full rounded-lg border border-slate-800 bg-slate-950">
          <ReactFlow nodes={nodes} edges={edges} fitView>
            <Background color="#1e293b" gap={16} />
            <Controls />
            <MiniMap nodeColor="#38bdf8" maskColor="rgba(2,6,23,0.8)" />
          </ReactFlow>
        </div>
      </div>
    </OpsShell>
  );
}
