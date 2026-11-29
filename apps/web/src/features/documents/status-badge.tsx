import { BadgeCheck, CircleCheck, CircleDashed, CircleSlash, CircleX, LoaderCircle, TriangleAlert } from "lucide-react";

import type { DocumentStatus } from "@/api/types";
import { cn } from "@/lib/cn";

const STATUSES: Record<DocumentStatus, { label: string; className: string; Icon: typeof CircleCheck }> = {
  queued: { label: "Queued", className: "bg-sky-50 text-sky-800 ring-sky-200", Icon: CircleDashed },
  processing: { label: "Reading", className: "bg-sky-50 text-sky-800 ring-sky-200", Icon: LoaderCircle },
  valid: { label: "Valid", className: "bg-emerald-50 text-emerald-800 ring-emerald-200", Icon: CircleCheck },
  approved: { label: "Approved", className: "bg-indigo-50 text-indigo-800 ring-indigo-200", Icon: BadgeCheck },
  needs_review: { label: "Needs review", className: "bg-amber-50 text-amber-900 ring-amber-200", Icon: TriangleAlert },
  rejected: { label: "Not an invoice", className: "bg-zinc-100 text-zinc-700 ring-zinc-200", Icon: CircleSlash },
  failed: { label: "Failed", className: "bg-red-50 text-red-800 ring-red-200", Icon: CircleX },
};

export function statusLabel(status: DocumentStatus): string {
  return STATUSES[status].label;
}

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const { label, className, Icon } = STATUSES[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset",
        className,
      )}
    >
      <Icon aria-hidden className={cn("size-3.5", status === "processing" && "animate-spin")} />
      {label}
    </span>
  );
}
