import { LoginForm } from "@/components/LoginForm";
import { PORTAL_PASSWORD, type Agent } from "@/lib/types";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

const agents: Agent[] = [
  {
    agentId: "44444444-4444-4444-8444-444444444444",
    displayName: "Luis Ortega",
    email: "luis.ortega@clouddesk.example",
    role: "agent",
    team: "billing",
    status: "available",
    maxConcurrent: 12,
  },
];

describe("LoginForm", () => {
  it("rejects an unknown email and a wrong password", async () => {
    const user = userEvent.setup();
    const onSignIn = vi.fn();
    render(<LoginForm agents={agents} onSignIn={onSignIn} />);

    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Email is required");

    await user.type(screen.getByLabelText("Email"), "missing@clouddesk.example");
    await user.type(screen.getByLabelText("Password"), PORTAL_PASSWORD);
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent("No agent uses that email");

    await user.clear(screen.getByLabelText("Email"));
    await user.type(screen.getByLabelText("Email"), "luis.ortega@clouddesk.example");
    await user.clear(screen.getByLabelText("Password"));
    await user.type(screen.getByLabelText("Password"), "nope");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Password does not match");
    expect(onSignIn).not.toHaveBeenCalled();
  });

  it("signs in an agent", async () => {
    const user = userEvent.setup();
    const onSignIn = vi.fn();
    render(<LoginForm agents={agents} onSignIn={onSignIn} />);
    await user.click(screen.getByRole("button", { name: "Luis Ortega" }));
    await user.type(screen.getByLabelText("Password"), PORTAL_PASSWORD);
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(onSignIn).toHaveBeenCalledWith(expect.objectContaining({ portalRole: "agent", team: "billing" }));
  });
});
