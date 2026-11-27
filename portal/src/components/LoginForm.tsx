"use client";

import { PORTAL_PASSWORD } from "@/lib/types";
import { roleLabel, toSession } from "@/lib/rules";
import type { Agent, Session } from "@/lib/types";
import { useState } from "react";

export function LoginForm({
  agents,
  onSignIn,
}: {
  agents: Agent[];
  onSignIn: (session: Session) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const match = agents.find((agent) => agent.email.toLowerCase() === email.trim().toLowerCase());
    if (!email.trim()) {
      setError("Email is required");
      return;
    }
    if (!match) {
      setError("No agent uses that email");
      return;
    }
    if (password !== PORTAL_PASSWORD) {
      setError("Password does not match");
      return;
    }
    setError("");
    onSignIn(toSession(match));
  }

  return (
    <form className="login-card" onSubmit={submit}>
      <p className="eyebrow">CloudDesk</p>
      <h1>Sign in to the desk</h1>
      <p className="lede">Agent and lead access for the live queue. Local password is {PORTAL_PASSWORD}.</p>
      <label>
        Email
        <input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="username" />
      </label>
      <label>
        Password
        <input
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete="current-password"
        />
      </label>
      {error ? (
        <p className="alert" role="alert">
          {error}
        </p>
      ) : null}
      <button type="submit">Sign in</button>
      <div className="directory">
        <p>Directory</p>
        <ul>
          {agents.map((agent) => (
            <li key={agent.agentId}>
              <button type="button" onClick={() => setEmail(agent.email)}>
                {agent.displayName}
              </button>
              <span>
                {roleLabel(toSession(agent).portalRole)} · {agent.team}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </form>
  );
}
