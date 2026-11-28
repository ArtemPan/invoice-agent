import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { type Severity, SEVERITY_STYLES } from "./highlights";

export function Field({ label, severity, children }: { label: string; severity?: Severity; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd
        data-severity={severity}
        className={cn("mt-0.5 -mx-1.5 rounded px-1.5 py-0.5 text-sm", severity && SEVERITY_STYLES[severity])}
      >
        {children ?? <span className="text-muted">Not on the document</span>}
      </dd>
    </div>
  );
}
