import type { Issue } from "@/api/types";

export type Severity = Issue["severity"];

export type Highlights = {
  severityOf(field: string): Severity | undefined;
  lineSeverity(index: number): Severity | undefined;
};

const LINE_FIELD = /^line_items\[(\d+)\]/;

function stronger(current: Severity | undefined, next: Severity): Severity {
  return current === "error" ? current : next;
}

export function highlightsFor(issues: readonly Issue[]): Highlights {
  const fields = new Map<string, Severity>();
  const lines = new Map<number, Severity>();
  for (const issue of issues) {
    fields.set(issue.field, stronger(fields.get(issue.field), issue.severity));
    const line = LINE_FIELD.exec(issue.field);
    if (line) {
      const index = Number(line[1]);
      lines.set(index, stronger(lines.get(index), issue.severity));
    }
  }
  return {
    severityOf: (field) => fields.get(field),
    lineSeverity: (index) => lines.get(index),
  };
}

export const SEVERITY_STYLES: Record<Severity, string> = {
  error: "bg-red-50 text-red-900 ring-1 ring-inset ring-red-300",
  warning: "bg-amber-50 text-amber-950 ring-1 ring-inset ring-amber-300",
};
