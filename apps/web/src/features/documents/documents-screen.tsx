"use client";

import { Download } from "lucide-react";
import { useSearchParams } from "next/navigation";

import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { useMe } from "@/features/auth/queries";
import { InboxCard } from "@/features/inbox/inbox-card";

import { DocumentsTable } from "./documents-table";
import { useDocuments } from "./queries";
import { StatusFilter, parseStatus } from "./status-filter";
import { UploadZone } from "./upload-zone";

export function DocumentsScreen() {
  const status = parseStatus(useSearchParams().get("status"));
  const documents = useDocuments(status);
  const uploads = useMe().data?.uploads;
  const outOfUploads = uploads?.limit != null && uploads.used >= uploads.limit;

  return (
    <>
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold">Documents</h1>
        <p className="text-muted">Upload supplier invoices and see what was read and what did not add up.</p>
      </div>

      <UploadZone disabled={outOfUploads} />
      <InboxCard />
      {outOfUploads ? (
        <Alert>You have used all your uploads for now. The examples below are still yours to explore.</Alert>
      ) : null}

      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <StatusFilter current={status} />
          <a
            href={`/api/invoices/export.csv${status ? `?status=${status}` : ""}`}
            download
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium text-muted hover:bg-white hover:text-ink"
          >
            <Download aria-hidden className="size-4" /> Export CSV
          </a>
        </div>
        <Card>
          {documents.isPending ? (
            <div className="grid place-items-center py-16 text-muted">
              <Spinner className="size-6" />
            </div>
          ) : documents.isError ? (
            <div className="p-5">
              <Alert tone="error">{documents.error.message}</Alert>
            </div>
          ) : documents.data.items.length === 0 ? (
            <p className="px-5 py-16 text-center text-muted">
              {status ? "No documents with this status." : "No documents yet. Upload a PDF to start."}
            </p>
          ) : (
            <DocumentsTable documents={documents.data.items} />
          )}
        </Card>
      </div>
    </>
  );
}
