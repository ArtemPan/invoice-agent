import Link from "next/link";

import type { DocumentStatus } from "@/api/types";
import { cn } from "@/lib/cn";

import { statusLabel } from "./status-badge";

export const FILTERS: readonly (DocumentStatus | undefined)[] = [
  undefined,
  "needs_review",
  "valid",
  "approved",
  "rejected",
  "failed",
];

export function parseStatus(value: string | null): DocumentStatus | undefined {
  return FILTERS.find((status) => status === value);
}

export function StatusFilter({ current }: { current: DocumentStatus | undefined }) {
  return (
    <nav aria-label="Filter by status" className="flex flex-wrap gap-1">
      {FILTERS.map((status) => (
        <Link
          key={status ?? "all"}
          href={status ? `/documents?status=${status}` : "/documents"}
          aria-current={status === current ? "page" : undefined}
          className={cn(
            "rounded-lg px-3 py-1.5 text-sm font-medium text-muted transition-colors hover:bg-white hover:text-ink",
            status === current && "bg-white text-ink shadow-sm ring-1 ring-line",
          )}
        >
          {status ? statusLabel(status) : "All"}
        </Link>
      ))}
    </nav>
  );
}
