"use client";

import { Check, Copy, Mail, RefreshCw } from "lucide-react";
import { useState } from "react";

import type { InboxMessage } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { formatDateTime } from "@/lib/format";

import { useCheckInbox, useInbox } from "./queries";

function CopyAddress({ address }: { address: string }) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    await navigator.clipboard.writeText(address);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }
  return (
    <Button variant="secondary" onClick={() => void copy()} aria-label="Copy the address">
      {copied ? <Check aria-hidden className="size-4" /> : <Copy aria-hidden className="size-4" />}
      {copied ? "Copied" : "Copy"}
    </Button>
  );
}

function Received({ message }: { message: InboxMessage }) {
  return (
    <li className="flex flex-col gap-0.5 px-5 py-2.5 text-sm sm:flex-row sm:items-baseline sm:gap-3">
      <span className="shrink-0 text-xs text-muted">{formatDateTime(message.received_at)}</span>
      <span className="truncate font-medium">{message.subject || "(no subject)"}</span>
      <span className="truncate text-muted">{message.sender}</span>
      <span className={message.queued ? "ml-auto shrink-0 text-emerald-700" : "ml-auto shrink-0 text-amber-800"}>
        {message.outcome}
      </span>
    </li>
  );
}

export function InboxCard() {
  const inbox = useInbox();
  const check = useCheckInbox();
  const [nothingNew, setNothingNew] = useState(false);

  function checkNow() {
    const latest = inbox.data?.messages[0]?.id;
    setNothingNew(false);
    check.mutate(undefined, { onSuccess: (checked) => setNothingNew(checked.messages[0]?.id === latest) });
  }

  if (!inbox.data?.enabled || !inbox.data.address) {
    return null;
  }

  return (
    <Card>
      <div className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
        <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-brand/10 text-brand">
          <Mail aria-hidden className="size-5" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm text-muted">Or forward invoices by email to your own address:</p>
          <p className="truncate font-mono text-sm font-medium">{inbox.data.address}</p>
        </div>
        <div className="flex gap-2">
          <CopyAddress address={inbox.data.address} />
          <Button variant="secondary" onClick={checkNow} disabled={check.isPending}>
            {check.isPending ? <Spinner /> : <RefreshCw aria-hidden className="size-4" />}
            Check mail now
          </Button>
        </div>
      </div>
      <p className="border-t border-line bg-canvas/60 px-5 py-2.5 text-xs text-muted">
        New mail is picked up within seconds and then read by the model, which takes about ten more. The free server
        sleeps when nobody visits, so keep this page open after sending: it keeps the server awake.
      </p>
      {nothingNew ? (
        <p role="status" className="px-5 pb-3 text-sm text-muted">
          No new mail yet. Delivery to Gmail can take a moment; it will appear here on its own.
        </p>
      ) : null}
      {check.error ? (
        <div className="px-5 pb-4">
          <Alert tone="error">{check.error.message}</Alert>
        </div>
      ) : null}
      {inbox.data.messages.length > 0 ? (
        <ul className="divide-y divide-line border-t border-line">
          {inbox.data.messages.slice(0, 5).map((message) => (
            <Received key={message.id} message={message} />
          ))}
        </ul>
      ) : null}
    </Card>
  );
}
