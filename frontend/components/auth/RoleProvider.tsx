"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

import { ActorIdentity, ActorRole } from "@/lib/api";

interface RoleContextValue {
  actor: ActorIdentity;
  setRole: (role: ActorRole) => void;
  setActorId: (id: string) => void;
}

const DEFAULT_ACTOR: ActorIdentity = {
  actorId: "operator-analyst-01",
  actorRole: "analyst",
};

const RoleContext = createContext<RoleContextValue>({
  actor: DEFAULT_ACTOR,
  setRole: () => {},
  setActorId: () => {},
});

const ROLE_DEFAULT_IDS: Record<ActorRole, string> = {
  citizen: "citizen-reporter-01",
  analyst: "operator-analyst-01",
  responder: "field-responder-01",
  clinician_reviewer: "dr-clinician-reviewer-01",
};

export function RoleProvider({ children }: { children: React.ReactNode }) {
  const [actor, setActor] = useState<ActorIdentity>(DEFAULT_ACTOR);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("pz_dev_actor");
      if (saved) {
        const parsed = JSON.parse(saved) as ActorIdentity;
        if (parsed.actorRole && parsed.actorId) {
          queueMicrotask(() => setActor(parsed));
        }
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const persist = (next: ActorIdentity) => {
    setActor(next);
    try {
      window.localStorage.setItem("pz_dev_actor", JSON.stringify(next));
    } catch {
      // ignore storage errors
    }
  };

  const setRole = (role: ActorRole) => {
    persist({ actorRole: role, actorId: ROLE_DEFAULT_IDS[role] });
  };

  const setActorId = (id: string) => {
    persist({ ...actor, actorId: id });
  };

  return (
    <RoleContext.Provider value={{ actor, setRole, setActorId }}>
      {children}
    </RoleContext.Provider>
  );
}

export function useActor(): RoleContextValue {
  return useContext(RoleContext);
}
