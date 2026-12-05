"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import React from "react";

import { useActor } from "@/components/auth/RoleProvider";
import { ActorRole } from "@/lib/api";

const ROLES: { value: ActorRole; label: string }[] = [
  { value: "citizen", label: "Citizen (Read / Submit)" },
  { value: "analyst", label: "Analyst (Verify / Compile)" },
  { value: "responder", label: "Responder (Approve / Ack)" },
  { value: "clinician_reviewer", label: "Clinician Reviewer (Clinical Gate)" },
];

export function OpsShell({
  children,
  incidentId,
}: {
  children: React.ReactNode;
  incidentId?: string;
}) {
  const pathname = usePathname();
  const { actor, setRole } = useActor();

  const navItems = [
    { href: "/", label: "Overview", badge: "Live" },
    { href: "/incidents/new", label: "New Incident", badge: "Intake" },
    { href: "/handoff", label: "QR Handoff", badge: "Redeem" },
  ];

  const incidentItems = incidentId
    ? [
        { href: `/incidents/${incidentId}`, label: "Intelligence Workspace", badge: "4-Pane" },
        { href: `/incidents/${incidentId}/graph`, label: "Evidence Graph", badge: "Flow" },
        { href: `/incidents/${incidentId}/simulator`, label: "Scenario Simulator", badge: "4-Layer" },
        { href: `/incidents/${incidentId}/audit`, label: "Audit History", badge: "SHA-256" },
      ]
    : [];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-sky-600 focus:px-3 focus:py-2 focus:text-xs focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>
      <header className="border-b border-slate-800 bg-slate-900/95">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <Link href="/" className="group flex items-center gap-3">
            <Image
              src="/logo.svg"
              alt="PROTOCOL ZERO logo"
              width={36}
              height={36}
              priority
              className="h-9 w-9 shrink-0 rounded-lg transition-transform group-hover:scale-105"
            />
            <div>
              <span className="block text-lg font-bold tracking-wider text-slate-100 group-hover:text-white">
                PROTOCOL ZERO
              </span>
              <p className="text-xs text-slate-400">
                Human Intent. Verified Action. — Evidence-to-Action Compiler
              </p>
            </div>
          </Link>

          <div className="flex flex-wrap items-center gap-3">
            <span
              title="Development-mode role simulation only. Not production IdP authentication."
              className="rounded border border-amber-700/60 bg-amber-950/50 px-2.5 py-1 text-[11px] font-medium text-amber-300"
            >
              DEV AUTH SIMULATION
            </span>
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <span className="text-slate-400">Role:</span>
              <select
                aria-label="Simulated operator role"
                value={actor.actorRole}
                onChange={(e) => setRole(e.target.value as ActorRole)}
                className="rounded border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-100 focus:border-sky-500 focus:outline-none"
              >
                {ROLES.map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
      </header>

      <div className="mx-auto grid max-w-7xl grid-cols-1 gap-6 px-6 py-6 lg:grid-cols-12">
        <aside className="space-y-5 rounded-lg border border-slate-800 bg-slate-900/60 p-4 lg:col-span-3 xl:col-span-2">
          <div>
            <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Platform
            </p>
            <nav aria-label="Platform navigation" className="space-y-1">
              {navItems.map((item) => {
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    className={`flex items-center justify-between rounded px-3 py-2 text-xs transition ${
                      active
                        ? "border border-slate-700 bg-slate-800 font-semibold text-white"
                        : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-200"
                    }`}
                  >
                    <span>{item.label}</span>
                    <span className="text-[10px] uppercase text-slate-500">{item.badge}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          {incidentItems.length > 0 && (
            <div className="border-t border-slate-800 pt-4">
              <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-sky-400">
                Active Incident
              </p>
              <nav aria-label="Active incident navigation" className="space-y-1">
                {incidentItems.map((item) => {
                  const active = pathname === item.href;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      aria-current={active ? "page" : undefined}
                      className={`flex items-center justify-between rounded px-3 py-2 text-xs transition ${
                        active
                          ? "border border-sky-700/60 bg-sky-950/40 font-semibold text-sky-200"
                          : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-200"
                      }`}
                    >
                      <span>{item.label}</span>
                      <span className="text-[10px] uppercase text-slate-500">{item.badge}</span>
                    </Link>
                  );
                })}
              </nav>
            </div>
          )}

          <div className="border-t border-slate-800 pt-4 text-[11px] text-slate-500">
            <p className="font-semibold text-slate-400">Core Invariant</p>
            <p className="mt-1 leading-relaxed">
              Gemini proposes. Deterministic rules evaluate. Authorized humans decide.
            </p>
          </div>
        </aside>

        <main id="main-content" tabIndex={-1} className="space-y-6 lg:col-span-9 xl:col-span-10 focus:outline-none">
          {children}
        </main>
      </div>
    </div>
  );
}
