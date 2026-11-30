import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ChatScreen } from "./chat-screen";

function renderChat() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ChatScreen />
    </QueryClientProvider>,
  );
}

function answer(status: number, body: unknown) {
  const fetchMock = vi.fn<(request: Request) => Promise<Response>>(
    async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("ChatScreen", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("asks a suggested question and shows the answer, the steps and the invoices", async () => {
    const fetchMock = answer(200, {
      answer: "One invoice needs review: 2611-1112 from Lowe and Sons.",
      steps: [{ tool: "needs_attention", arguments: {} }],
      documents: [{ id: "d1", label: "2611-1112 · Lowe and Sons" }],
    });
    renderChat();

    await userEvent.click(screen.getByRole("button", { name: "Which invoices need my attention?" }));

    expect(await screen.findByText(/One invoice needs review/)).toBeInTheDocument();
    expect(screen.getByText("Checked what needs review")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /2611-1112 · Lowe and Sons/ })).toHaveAttribute("href", "/documents/d1");
    const [request] = fetchMock.mock.calls[0];
    expect(await request.json()).toEqual({ messages: [{ role: "user", text: "Which invoices need my attention?" }] });
  });

  it("shows a list in the answer as a list", async () => {
    answer(200, {
      answer: "Two invoices need review:\n\n- 032 from Roche\n- 046 from Clark, Newman and Johnson",
      steps: [],
      documents: [],
    });
    renderChat();

    await userEvent.type(screen.getByLabelText("Your question"), "Anything wrong?{Enter}");

    expect(await screen.findByText("Two invoices need review:")).toBeInTheDocument();
    const items = screen.getAllByRole("listitem").map((item) => item.textContent);
    expect(items).toEqual(["032 from Roche", "046 from Clark, Newman and Johnson"]);
  });

  it("ignores stray markers and dash bullets in the answer", async () => {
    answer(200, {
      answer: "–\n- 033 from Allen, Pearson and Jackson\n– 046 from Clark, Newman and Johnson",
      steps: [],
      documents: [],
    });
    renderChat();

    await userEvent.type(screen.getByLabelText("Your question"), "Anything wrong?{Enter}");

    await screen.findByText("033 from Allen, Pearson and Jackson");
    const items = screen.getAllByRole("listitem").map((item) => item.textContent);
    expect(items).toEqual(["033 from Allen, Pearson and Jackson", "046 from Clark, Newman and Johnson"]);
    expect(screen.queryByText("–")).not.toBeInTheDocument();
  });

  it("explains when the assistant cannot answer", async () => {
    answer(429, { error: { code: "chat_limit_reached", message: "you have asked 20 questions in the last 24 hours" } });
    renderChat();

    await userEvent.type(screen.getByLabelText("Your question"), "Anything new?{Enter}");

    expect(await screen.findByRole("alert")).toHaveTextContent("you have asked 20 questions");
    expect(screen.getByText("Anything new?")).toBeInTheDocument();
  });
});
