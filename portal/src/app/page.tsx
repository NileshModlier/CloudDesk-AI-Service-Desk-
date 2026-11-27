"use client";

import { useSession } from "@/lib/session";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

export default function HomePage() {
  const { session, ready } = useSession();
  const router = useRouter();

  useEffect(() => {
    if (!ready) {
      return;
    }
    router.replace(session ? "/queue" : "/login");
  }, [ready, router, session]);

  return <p className="muted page-pad">Opening the desk…</p>;
}
