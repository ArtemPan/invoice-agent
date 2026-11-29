import type { Invoice, InvoiceIn, LineItem, Party } from "@/api/types";
import { formatQuantity, formatUnitPrice } from "@/lib/format";

export type PartyDraft = { name: string; address: string; tax_id: string; email: string };
export type LineDraft = { description: string; quantity: string; unit_price: string; amount: string; tax_rate: string };
export type InvoiceDraft = {
  invoice_number: string;
  issue_date: string;
  due_date: string;
  currency: Invoice["currency"];
  purchase_order: string;
  supplier: PartyDraft;
  customer: PartyDraft;
  line_items: LineDraft[];
  subtotal: string;
  discount: string;
  tax_rate: string;
  tax_total: string;
  total: string;
};

export const EMPTY_LINE: LineDraft = { description: "", quantity: "1", unit_price: "", amount: "", tax_rate: "" };

const text = (value: string | null | undefined) => value ?? "";
const optional = (value: string) => (value.trim() === "" ? null : value.trim());

function partyDraft(party: Party): PartyDraft {
  return {
    name: party.name,
    address: text(party.address),
    tax_id: text(party.tax_id),
    email: text(party.email),
  };
}

function lineDraft(line: LineItem): LineDraft {
  return {
    description: line.description,
    quantity: formatQuantity(line.quantity),
    unit_price: formatUnitPrice(line.unit_price),
    amount: line.amount,
    tax_rate: line.tax_rate ? formatQuantity(line.tax_rate) : "",
  };
}

export function draftFrom(invoice: Invoice): InvoiceDraft {
  return {
    invoice_number: invoice.invoice_number,
    issue_date: invoice.issue_date,
    due_date: text(invoice.due_date),
    currency: invoice.currency,
    purchase_order: text(invoice.purchase_order),
    supplier: partyDraft(invoice.supplier),
    customer: partyDraft(invoice.customer),
    line_items: invoice.line_items.map(lineDraft),
    subtotal: invoice.subtotal,
    discount: text(invoice.discount),
    tax_rate: invoice.tax_rate ? formatQuantity(invoice.tax_rate) : "",
    tax_total: invoice.tax_total,
    total: invoice.total,
  };
}

function partyIn(party: PartyDraft) {
  return {
    name: party.name.trim(),
    address: optional(party.address),
    tax_id: optional(party.tax_id),
    email: optional(party.email),
  };
}

export function toInvoiceIn(draft: InvoiceDraft): InvoiceIn {
  return {
    invoice_number: draft.invoice_number.trim(),
    issue_date: draft.issue_date,
    due_date: optional(draft.due_date),
    currency: draft.currency,
    purchase_order: optional(draft.purchase_order),
    supplier: partyIn(draft.supplier),
    customer: partyIn(draft.customer),
    line_items: draft.line_items.map((line) => ({
      description: line.description.trim(),
      quantity: line.quantity.trim(),
      unit_price: line.unit_price.trim(),
      amount: line.amount.trim(),
      tax_rate: optional(line.tax_rate),
    })),
    subtotal: draft.subtotal.trim(),
    discount: optional(draft.discount),
    tax_rate: optional(draft.tax_rate),
    tax_total: draft.tax_total.trim(),
    total: draft.total.trim(),
  };
}
