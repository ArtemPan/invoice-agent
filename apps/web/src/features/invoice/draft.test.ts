import { describe, expect, it } from "vitest";

import type { Invoice } from "@/api/types";

import { draftFrom, toInvoiceIn } from "./draft";

const invoice: Invoice = {
  invoice_number: "INV-1042",
  issue_date: "2026-11-03",
  due_date: null,
  currency: "GBP",
  purchase_order: null,
  supplier: { name: "Northwind Office Supply Ltd", tax_id: "GB123456789", address: null, email: null },
  customer: { name: "Harbour Analytics Ltd" },
  line_items: [
    { description: "Standing desk", quantity: "2.0000", unit_price: "450.0000", amount: "900.00", tax_rate: "20.00" },
  ],
  subtotal: "900.00",
  discount: null,
  tax_rate: null,
  tax_total: "180.00",
  total: "1080.00",
};

describe("invoice drafts", () => {
  it("shows stored numbers the way people type them", () => {
    const [line] = draftFrom(invoice).line_items;

    expect(line).toEqual({
      description: "Standing desk",
      quantity: "2",
      unit_price: "450.00",
      amount: "900.00",
      tax_rate: "20",
    });
  });

  it("sends empty optional fields as null and trims the rest", () => {
    const draft = draftFrom(invoice);
    draft.invoice_number = "  INV-1042 ";
    draft.discount = " ";
    draft.total = "1080.00 ";

    const body = toInvoiceIn(draft);

    expect(body.invoice_number).toBe("INV-1042");
    expect(body.discount).toBeNull();
    expect(body.due_date).toBeNull();
    expect(body.supplier.address).toBeNull();
    expect(body.total).toBe("1080.00");
  });
});
