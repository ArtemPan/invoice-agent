import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Me } from "@/api/types";

import { GuestBanner } from "./guest-banner";

const NOW = new Date("2026-11-28T12:00:00Z");

function me(kind: Me["user"]["kind"], used: number, limit: number | null): Me {
  return {
    user: { id: "u1", kind, email: kind === "member" ? "ada@example.com" : null, expires_at: "2026-12-03T12:00:00Z" },
    uploads: { used, limit },
  };
}

describe("GuestBanner", () => {
  it("tells a guest what is left and how to keep their documents", () => {
    render(<GuestBanner me={me("guest", 2, 3)} now={NOW} />);

    expect(screen.getByText(/1 upload left/)).toBeInTheDocument();
    expect(screen.getByText(/kept for 5 more days/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Create an account" })).toHaveAttribute("href", "/register");
  });

  it("stays out of the way for members", () => {
    const { container } = render(<GuestBanner me={me("member", 0, 20)} now={NOW} />);

    expect(container).toBeEmptyDOMElement();
  });
});
