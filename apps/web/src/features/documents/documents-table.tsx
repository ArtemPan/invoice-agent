import Link from "next/link";

import type { DocumentSummary } from "@/api/types";
import { formatDateTime, formatMoney } from "@/lib/format";

import { StatusBadge } from "./status-badge";

export function DocumentsTable({ documents }: { documents: DocumentSummary[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-left text-sm">
        <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
          <tr>
            <th className="px-5 py-2.5 font-medium">Document</th>
            <th className="px-3 py-2.5 font-medium">Supplier</th>
            <th className="px-3 py-2.5 text-right font-medium">Total</th>
            <th className="px-3 py-2.5 font-medium">Status</th>
            <th className="px-5 py-2.5 text-right font-medium">Uploaded</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {documents.map((document) => (
            <DocumentRow key={document.id} document={document} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DocumentRow({ document }: { document: DocumentSummary }) {
  const invoice = document.invoice;
  return (
    <tr className="group relative hover:bg-canvas">
      <td className="px-5 py-3">
        <Link href={`/documents/${document.id}`} className="font-medium after:absolute after:inset-0">
          {document.filename}
        </Link>
        <div className="mt-0.5 flex items-center gap-2 text-xs text-muted">
          {invoice ? <span>{invoice.invoice_number}</span> : null}
          {document.origin === "sample" ? (
            <span className="rounded bg-zinc-100 px-1.5 py-px text-zinc-600">example</span>
          ) : null}
          {document.origin === "email" ? (
            <span className="rounded bg-sky-50 px-1.5 py-px text-sky-700">by email</span>
          ) : null}
        </div>
      </td>
      <td className="px-3 py-3">{invoice?.supplier_name ?? <span className="text-muted">-</span>}</td>
      <td className="px-3 py-3 text-right font-mono tabular-nums">
        {invoice ? formatMoney(invoice.total, invoice.currency) : <span className="text-muted">-</span>}
      </td>
      <td className="px-3 py-3">
        <div className="flex items-center gap-2">
          <StatusBadge status={document.status} />
          {document.issue_count > 0 ? (
            <span className="text-xs text-muted">
              {document.issue_count} {document.issue_count === 1 ? "issue" : "issues"}
            </span>
          ) : null}
        </div>
      </td>
      <td className="px-5 py-3 text-right text-muted">{formatDateTime(document.created_at)}</td>
    </tr>
  );
}
