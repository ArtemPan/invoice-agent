import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { InboxCard } from "./inbox-card";

function renderCard() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <InboxCard />
    </QueryClientProvider>,
  );
}

function answer(body: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } }),
    ),
  );
}

describe("InboxCard", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows the personal address and what arrived", async () => {
    answer({
      enabled: true,
      address: "invoice.agent.artem+k7f2m9q4xz@gmail.com",
      messages: [
        {
          id: "m1",
          received_at: "2026-11-29T20:00:00Z",
          sender: "Accounts <accounts@northwind.example>",
          subject: "Invoice INV-1042",
          queued: 1,
          outcome: "1 PDF queued",
        },
      ],
    });

    renderCard();

    expect(await screen.findByText("invoice.agent.artem+k7f2m9q4xz@gmail.com")).toBeInTheDocument();
    expect(screen.getByText("Invoice INV-1042")).toBeInTheDocument();
    expect(screen.getByText("1 PDF queued")).toBeInTheDocument();
  });

  it("stays hidden when mail is switched off", async () => {
    answer({ enabled: false, address: null, messages: [] });

    const { container } = renderCard();

    await vi.waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled());
    expect(container).toBeEmptyDOMElement();
  });
});
