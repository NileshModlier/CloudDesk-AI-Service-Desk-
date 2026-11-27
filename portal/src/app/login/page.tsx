"use client";

import { LoginForm } from "@/components/LoginForm";
import { fetchAgents } from "@/lib/api";
import { useSession } from "@/lib/session";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

export default function LoginPage() {
  const { session, ready, signIn } = useSession();
  const router = useRouter();
  const agents = useQuery({ queryKey: ["agents"], queryFn: fetchAgents });

  useEffect(() => {
    if (ready && session) {
      router.replace("/queue");
    }
  }, [ready, router, session]);

  return (
    <main className="login-page">
      {agents.isLoading ? <p className="muted">Loading the directory…</p> : null}
      {agents.isError ? (
        <p className="alert" role="alert">
          The agent directory is unavailable.
        </p>
      ) : null}
      {agents.data ? (
        <LoginForm
          agents={agents.data}
          onSignIn={(next) => {
            signIn(next);
            router.push("/queue");
          }}
        />
      ) : null}
    </main>
  );
}
