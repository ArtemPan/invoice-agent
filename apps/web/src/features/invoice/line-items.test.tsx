import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Invoice } from "@/api/types";

import { highlightsFor } from "./highlights";
import { LineItems } from "./line-items";

const invoice: Invoice = {
  invoice_number: "5501/11/2026",
  issue_date: "2026-11-07",
  due_date: "2026-12-22",
  currency: "GBP",
  purchase_order: null,
  supplier: { name: "Barry, Edwards and Mills" },
  customer: { name: "Fjord & Pine Studio GmbH" },
  line_items: [
    {
      description: "Whiteboard markers",
      quantity: "27.0000",
      unit_price: "8.4600",
      amount: "238.42",
      tax_rate: "20.00",
    },
    { description: "Cable tray", quantity: "20.0000", unit_price: "16.6200", amount: "332.40", tax_rate: "20.00" },
  ],
  subtotal: "570.82",
  tax_total: "114.16",
  total: "684.98",
};

describe("LineItems", () => {
  it("highlights the amount the checks disagreed with", () => {
    const highlights = highlightsFor([
      {
        code: "line_amount_mismatch",
        field: "line_items[0].amount",
        severity: "error",
        message: "27 × 8.46 is 228.42",
      },
    ]);

    render(<LineItems invoice={invoice} highlights={highlights} />);

    const [, markers, tray] = screen.getAllByRole("row");
    expect(within(markers).getByText("238.42 GBP")).toHaveAttribute("data-severity", "error");
    expect(within(markers).getByText("8.46")).not.toHaveAttribute("data-severity");
    expect(within(tray).getByText("332.40 GBP")).not.toHaveAttribute("data-severity");
  });

  it("highlights a total that does not add up", () => {
    const highlights = highlightsFor([
      { code: "total_mismatch", field: "total", severity: "error", message: "subtotal plus tax is 684.98" },
    ]);

    render(<LineItems invoice={invoice} highlights={highlights} />);

    expect(screen.getByText("684.98 GBP")).toHaveAttribute("data-severity", "error");
    expect(screen.getByText("570.82 GBP")).not.toHaveAttribute("data-severity");
  });
});

describe("Totals", () => {
  it("shows a discount and the rate printed in the totals", () => {
    const discounted: Invoice = {
      ...invoice,
      line_items: invoice.line_items.map((line) => ({ ...line, tax_rate: null })),
      discount: "57.08",
      tax_rate: "20.00",
      tax_total: "102.75",
      total: "616.49",
    };

    render(<LineItems invoice={discounted} highlights={highlightsFor([])} />);

    expect(screen.getByText("Discount")).toBeInTheDocument();
    expect(screen.getByText("-57.08 GBP")).toBeInTheDocument();
    expect(screen.getByText("Tax (20%)")).toBeInTheDocument();
  });
});
