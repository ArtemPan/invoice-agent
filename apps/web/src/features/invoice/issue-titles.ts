const TITLES: Record<string, string> = {
  line_amount_mismatch: "Line amount does not add up",
  subtotal_mismatch: "Subtotal does not match the lines",
  tax_mismatch: "Tax does not match the rates",
  tax_unchecked: "Tax rate not found",
  total_mismatch: "Total does not add up",
  due_before_issue: "Due date is before the issue date",
  issue_date_in_future: "Issue date is in the future",
  possible_duplicate: "Possibly a duplicate",
  price_increase: "Price went up",
  missing_field: "Field not found",
  unreadable_field: "Field could not be read",
};

export function issueTitle(code: string): string {
  return TITLES[code] ?? code.replaceAll("_", " ");
}
