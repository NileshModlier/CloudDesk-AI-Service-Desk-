"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import type { Session } from "./types";

const KEY = "clouddesk.session";

type SessionContextValue = {
  session: Session | null;
  ready: boolean;
  signIn: (session: Session) => void;
  signOut: () => void;
};

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const stored = window.sessionStorage.getItem(KEY);
    if (stored) {
      try {
        setSession(JSON.parse(stored) as Session);
      } catch {
        window.sessionStorage.removeItem(KEY);
      }
    }
    setReady(true);
  }, []);

  const value = useMemo<SessionContextValue>(
    () => ({
      session,
      ready,
      signIn(next) {
        window.sessionStorage.setItem(KEY, JSON.stringify(next));
        setSession(next);
      },
      signOut() {
        window.sessionStorage.removeItem(KEY);
        setSession(null);
      },
    }),
    [ready, session],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (!value) {
    throw new Error("SessionProvider is missing");
  }
  return value;
}
