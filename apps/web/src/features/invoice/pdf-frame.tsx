import { ExternalLink } from "lucide-react";

import { PdfPages } from "./pdf-pages";

export function PdfFrame({ documentId, filename }: { documentId: string; filename: string }) {
  const source = `/api/documents/${documentId}/file`;
  return (
    <div className="overflow-hidden rounded-xl border border-line bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-line px-4 py-2 text-sm">
        <span className="truncate text-muted">{filename}</span>
        <a
          href={source}
          target="_blank"
          rel="noreferrer"
          className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
        >
          Open <ExternalLink aria-hidden className="size-3.5" />
        </a>
      </div>
      <div className="max-h-[80vh] overflow-y-auto">
        <PdfPages url={source} title={filename} />
      </div>
    </div>
  );
}
