"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";

import { type DocumentDetail, isPending } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import { useDocument } from "@/features/documents/queries";
import { StatusBadge } from "@/features/documents/status-badge";

import { highlightsFor } from "./highlights";
import { InvoiceDetails } from "./invoice-details";
import { IssuesList } from "./issues-list";
import { LineItems } from "./line-items";
import { PdfFrame } from "./pdf-frame";
import { RunDetails } from "./run-details";

export function DocumentScreen() {
  const { id } = useParams<{ id: string }>();
  const document = useDocument(id);

  return (
    <>
      <Link
        href="/documents"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-ink"
      >
        <ArrowLeft aria-hidden className="size-4" /> All documents
      </Link>
      {document.isPending ? (
        <div className="grid place-items-center py-24 text-muted">
          <Spinner className="size-6" />
        </div>
      ) : document.isError ? (
        <Alert tone="error">{document.error.message}</Alert>
      ) : (
        <DocumentView document={document.data} />
      )}
    </>
  );
}

function DocumentView({ document }: { document: DocumentDetail }) {
  const highlights = highlightsFor(document.issues);
  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold break-all">{document.filename}</h1>
        <StatusBadge status={document.status} />
        {document.origin === "sample" ? <span className="text-sm text-muted">Example</span> : null}
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <div className="lg:sticky lg:top-6">
          <PdfFrame documentId={document.id} filename={document.filename} />
        </div>
        <div className="flex flex-col gap-4">
          <Outcome document={document} />
          <IssuesList issues={document.issues} />
          {document.invoice ? (
            <>
              <InvoiceDetails invoice={document.invoice} highlights={highlights} />
              <LineItems invoice={document.invoice} highlights={highlights} />
            </>
          ) : null}
          {document.processed_at ? <RunDetails document={document} /> : null}
        </div>
      </div>
    </>
  );
}

function Outcome({ document }: { document: DocumentDetail }) {
  if (isPending(document.status)) {
    return (
      <Alert>
        <span className="inline-flex items-center gap-2">
          <Spinner /> Reading the document. This usually takes 10 to 20 seconds.
        </span>
      </Alert>
    );
  }
  if (document.status === "rejected") {
    return (
      <Alert>
        This document was recognised as something other than an invoice, such as a quote, a credit note or a newsletter,
        so nothing was extracted.
      </Alert>
    );
  }
  if (document.status === "failed") {
    return <Alert tone="error">Processing failed: {document.error ?? "unknown error"}.</Alert>;
  }
  if (document.status === "valid") {
    return <Alert>Every check passed: the lines, the subtotal, the tax and the total add up.</Alert>;
  }
  return null;
}
