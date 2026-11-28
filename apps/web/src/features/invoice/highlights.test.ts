import { describe, expect, it } from "vitest";

import type { Issue } from "@/api/types";

import { highlightsFor } from "./highlights";

const issue = (field: string, severity: Issue["severity"] = "error"): Issue => ({
  code: "test",
  field,
  severity,
  message: "test",
});

describe("highlightsFor", () => {
  it("marks the exact field and the line it belongs to", () => {
    const highlights = highlightsFor([issue("line_items[2].amount"), issue("total")]);

    expect(highlights.severityOf("line_items[2].amount")).toBe("error");
    expect(highlights.severityOf("total")).toBe("error");
    expect(highlights.lineSeverity(2)).toBe("error");
    expect(highlights.lineSeverity(0)).toBeUndefined();
    expect(highlights.severityOf("subtotal")).toBeUndefined();
  });

  it("keeps an error when a warning arrives for the same field", () => {
    const highlights = highlightsFor([issue("issue_date"), issue("issue_date", "warning")]);

    expect(highlights.severityOf("issue_date")).toBe("error");
  });

  it("shows a warning on its own", () => {
    expect(highlightsFor([issue("due_date", "warning")]).severityOf("due_date")).toBe("warning");
  });
});
