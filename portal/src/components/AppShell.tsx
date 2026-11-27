"use client";

import { roleLabel } from "@/lib/rules";
import { useSession } from "@/lib/session";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { session, ready, signOut } = useSession();
  const router = useRouter();

  useEffect(() => {
    if (ready && !session) {
      router.replace("/login");
    }
  }, [ready, router, session]);

  if (!ready || !session) {
    return <p className="muted page-pad">Opening the desk…</p>;
  }

  return (
    <div className="shell">
      <aside className="rail">
        <p className="mark">CloudDesk</p>
        <p className="rail-label">Service desk</p>
        <nav>
          <a href="/queue">Queue</a>
          <a href="/approvals">Approvals</a>
        </nav>
        <div className="who">
          <strong>{session.displayName}</strong>
          <span>
            {roleLabel(session.portalRole)} · {session.team}
          </span>
          <button
            type="button"
            onClick={() => {
              signOut();
              router.replace("/login");
            }}
          >
            Sign out
          </button>
        </div>
      </aside>
      <main>{children}</main>
    </div>
  );
}
