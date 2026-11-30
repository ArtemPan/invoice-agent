const STEP_LABELS: Record<string, string> = {
  search_invoices: "Searched invoices",
  spending_by_supplier: "Added up spending",
  price_changes: "Checked price changes",
  invoice_details: "Opened an invoice",
  needs_attention: "Checked what needs review",
};

export function stepLabel(tool: string): string {
  return STEP_LABELS[tool] ?? tool.replaceAll("_", " ");
}
