import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { UploadZone } from "./upload-zone";

function renderZone() {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <UploadZone />
    </QueryClientProvider>,
  );
}

function answer(status: number, body: unknown) {
  return vi.fn(async () => new Response(JSON.stringify(body), { status }));
}

const pdf = () => new File(["%PDF-1.7"], "invoice.pdf", { type: "application/pdf" });

describe("UploadZone", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("sends the chosen PDF to the API", async () => {
    const fetchMock = answer(202, { id: "d1", status: "queued" });
    vi.stubGlobal("fetch", fetchMock);
    renderZone();

    await userEvent.upload(screen.getByLabelText(/Drop invoice PDFs here/), pdf());

    expect(fetchMock).toHaveBeenCalledWith("/api/documents", expect.objectContaining({ method: "POST" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("explains why the API refused the upload", async () => {
    vi.stubGlobal(
      "fetch",
      answer(429, {
        error: {
          code: "upload_limit_reached",
          message: "guests can upload 3 documents, create an account to upload more",
        },
      }),
    );
    renderZone();

    await userEvent.upload(screen.getByLabelText(/Drop invoice PDFs here/), pdf());

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "invoice.pdf: guests can upload 3 documents, create an account to upload more",
    );
  });
});
