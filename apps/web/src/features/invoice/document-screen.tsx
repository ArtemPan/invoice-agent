"use client";

import { ArrowLeft, BadgeCheck, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";

import { type DocumentDetail, isPending } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { useDocument } from "@/features/documents/queries";
import { StatusBadge } from "@/features/documents/status-badge";

import { highlightsFor } from "./highlights";
import { InvoiceDetails } from "./invoice-details";
import { InvoiceEditor } from "./invoice-editor";
import { IssuesList } from "./issues-list";
import { LineItems } from "./line-items";
import { PdfFrame } from "./pdf-frame";
import { useApprove, useDeleteDocument } from "./queries";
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

const EDITABLE = new Set<DocumentDetail["status"]>(["valid", "needs_review", "approved"]);

function DocumentView({ document }: { document: DocumentDetail }) {
  const highlights = highlightsFor(document.issues);
  const [editing, setEditing] = useState(false);
  const approve = useApprove(document.id);
  const remove = useDeleteDocument(document.id);
  const invoice = document.invoice;
  const canEdit = invoice !== null && EDITABLE.has(document.status) && !editing;
  const hasErrors = document.issues.some((issue) => issue.severity === "error");
  const canApprove = !editing && !hasErrors && (document.status === "valid" || document.status === "needs_review");

  function confirmDelete() {
    if (window.confirm(`Delete ${document.filename}? This cannot be undone.`)) {
      remove.mutate();
    }
  }

  return (
    <>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold break-all">{document.filename}</h1>
        <StatusBadge status={document.status} />
        {document.origin === "sample" ? <span className="text-sm text-muted">Example</span> : null}
        <div className="ml-auto flex gap-2">
          {canEdit ? (
            <Button variant="secondary" onClick={() => setEditing(true)}>
              <Pencil aria-hidden className="size-4" /> Edit
            </Button>
          ) : null}
          {canApprove ? (
            <Button onClick={() => approve.mutate()} disabled={approve.isPending}>
              {approve.isPending ? <Spinner /> : <BadgeCheck aria-hidden className="size-4" />}
              {document.status === "needs_review" ? "Approve anyway" : "Approve"}
            </Button>
          ) : null}
          {!editing ? (
            <Button variant="ghost" aria-label="Delete document" onClick={confirmDelete} disabled={remove.isPending}>
              <Trash2 aria-hidden className="size-4" />
            </Button>
          ) : null}
        </div>
      </div>
      {approve.error ? <Alert tone="error">{approve.error.message}</Alert> : null}
      {remove.error ? <Alert tone="error">{remove.error.message}</Alert> : null}
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <div className="lg:sticky lg:top-6">
          <PdfFrame documentId={document.id} filename={document.filename} />
        </div>
        <div className="flex flex-col gap-4">
          <Outcome document={document} />
          <IssuesList issues={document.issues} />
          {invoice && editing ? (
            <InvoiceEditor
              documentId={document.id}
              invoice={invoice}
              highlights={highlights}
              onDone={() => setEditing(false)}
            />
          ) : null}
          {invoice && !editing ? (
            <>
              <InvoiceDetails invoice={invoice} highlights={highlights} />
              <LineItems invoice={invoice} highlights={highlights} />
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
    return (
      <Alert>Every check passed: the lines, the subtotal, the tax and the total add up. Approve it to export.</Alert>
    );
  }
  if (document.status === "approved") {
    return <Alert>Approved and ready to export.</Alert>;
  }
  if (document.status === "needs_review" && document.issues.every((issue) => issue.severity === "warning")) {
    return (
      <Alert>
        The numbers add up, but something about this invoice needs a decision. Approve it anyway if it is expected, or
        delete it if it is a duplicate.
      </Alert>
    );
  }
  if (document.status === "needs_review") {
    return <Alert>Compare the highlighted values with the PDF. Use Edit to correct what was read wrongly.</Alert>;
  }
  return null;
}
