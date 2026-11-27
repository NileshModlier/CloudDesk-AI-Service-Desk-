import { ReviewQueue } from "@/components/ReviewQueue";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

describe("ReviewQueue", () => {
  it("shows an empty review queue", () => {
    render(
      <ReviewQueue proposals={[]} unavailable={false} pending={false} error="" onDecide={async () => undefined} />,
    );
    expect(screen.getByRole("heading", { name: "Approvals" })).toBeInTheDocument();
    expect(screen.getByText("No approval requests.")).toBeInTheDocument();
    expect(screen.queryByText(/assistant/i)).not.toBeInTheDocument();
  });

  it("keeps the empty line when review is down", () => {
    render(
      <ReviewQueue proposals={[]} unavailable pending={false} error="" onDecide={async () => undefined} />,
    );
    expect(screen.getByText("No approval requests.")).toBeInTheDocument();
    expect(screen.getByText("Proposal review is unavailable.")).toBeInTheDocument();
  });
});
