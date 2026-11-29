"use client";

import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import Link from "next/link";

import type { PriceChange } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Card } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/cn";
import { formatDate, formatUnitPrice } from "@/lib/format";

import { usePriceChanges } from "./queries";

function Change({ change }: { change: PriceChange }) {
  const up = Number(change.change_percent) > 0;
  const Icon = up ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={cn("inline-flex items-center gap-1 font-semibold", up ? "text-red-700" : "text-emerald-700")}>
      <Icon aria-hidden className="size-4" />
      {up ? "+" : ""}
      {change.change_percent}%
    </span>
  );
}

function PriceRow({ change }: { change: PriceChange }) {
  return (
    <tr>
      <td className="px-5 py-3">
        <div className="font-medium">{change.description}</div>
        <div className="text-xs text-muted">{change.supplier}</div>
      </td>
      <td className="px-3 py-3 text-right font-mono tabular-nums">
        {formatUnitPrice(change.before.unit_price)} {change.currency}
        <div className="font-sans text-xs text-muted">
          {change.before.invoice_number}, {formatDate(change.before.issued)}
        </div>
      </td>
      <td className="px-3 py-3 text-right font-mono tabular-nums">
        {formatUnitPrice(change.after.unit_price)} {change.currency}
        <div className="font-sans text-xs text-muted">
          <Link href={`/documents/${change.after.document_id}`} className="hover:underline">
            {change.after.invoice_number}
          </Link>
          , {formatDate(change.after.issued)}
        </div>
      </td>
      <td className="px-5 py-3 text-right">
        <Change change={change} />
      </td>
    </tr>
  );
}

export function PricesScreen() {
  const changes = usePriceChanges();
  return (
    <>
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold">Price changes</h1>
        <p className="text-muted">
          Every item whose unit price changed between two invoices from the same supplier, newest first. Increases of 5%
          or more are also flagged on the invoice itself.
        </p>
      </div>
      <Card>
        {changes.isPending ? (
          <div className="grid place-items-center py-16 text-muted">
            <Spinner className="size-6" />
          </div>
        ) : changes.isError ? (
          <div className="p-5">
            <Alert tone="error">{changes.error.message}</Alert>
          </div>
        ) : changes.data.length === 0 ? (
          <p className="px-5 py-16 text-center text-muted">
            No price changes yet. They appear once two invoices from one supplier list the same item.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b border-line text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-5 py-2.5 font-medium">Item</th>
                  <th className="px-3 py-2.5 text-right font-medium">Before</th>
                  <th className="px-3 py-2.5 text-right font-medium">Now</th>
                  <th className="px-5 py-2.5 text-right font-medium">Change</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {changes.data.map((change) => (
                  <PriceRow key={`${change.after.document_id}-${change.description}`} change={change} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
