import type { DocumentDetail } from "@/api/types";
import { formatCount, formatDuration } from "@/lib/format";

export function RunDetails({ document }: { document: DocumentDetail }) {
  const parts = [
    document.model_version,
    `${formatCount(document.usage.input_tokens)} input and ${formatCount(document.usage.output_tokens)} output tokens`,
    `${document.attempts} ${document.attempts === 1 ? "read" : "reads"}`,
    document.processed_at
      ? `${formatDuration(document.created_at, document.processed_at)} from upload to result`
      : null,
  ];
  return <p className="text-xs text-muted">{parts.filter(Boolean).join(" · ")}</p>;
}
