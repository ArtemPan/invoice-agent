"use client";

import { Plus, Trash2 } from "lucide-react";
import { type FormEvent, useId, useState } from "react";

import type { Invoice } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/cn";

import { EMPTY_LINE, type InvoiceDraft, type LineDraft, type PartyDraft, draftFrom, toInvoiceIn } from "./draft";
import { type Highlights, type Severity } from "./highlights";
import { useCorrectInvoice } from "./queries";

const CURRENCIES: Invoice["currency"][] = ["GBP", "EUR", "USD"];

const INPUT = "h-9 w-full rounded-md border border-line bg-white px-2.5 text-sm outline-none focus:border-brand";
const FLAGGED: Record<Severity, string> = {
  error: "border-red-400 bg-red-50",
  warning: "border-amber-400 bg-amber-50",
};

type FieldProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  severity?: Severity;
  type?: "text" | "date";
  numeric?: boolean;
  className?: string;
};

function Input({ label, value, onChange, severity, type = "text", numeric = false, className }: FieldProps) {
  const id = useId();
  return (
    <div className={cn("flex flex-col gap-1", className)}>
      <label htmlFor={id} className="text-xs text-muted">
        {label}
      </label>
      <input
        id={id}
        type={type}
        value={value}
        inputMode={numeric ? "decimal" : undefined}
        onChange={(event) => onChange(event.target.value)}
        className={cn(INPUT, numeric && "text-right font-mono tabular-nums", severity && FLAGGED[severity])}
      />
    </div>
  );
}

function PartyFields({
  title,
  path,
  party,
  highlights,
  onChange,
}: {
  title: string;
  path: string;
  party: PartyDraft;
  highlights: Highlights;
  onChange: (party: PartyDraft) => void;
}) {
  const field = (key: keyof PartyDraft, label: string) => (
    <Input
      label={label}
      value={party[key]}
      severity={highlights.severityOf(`${path}.${key}`)}
      onChange={(value) => onChange({ ...party, [key]: value })}
    />
  );
  return (
    <fieldset className="flex flex-col gap-3">
      <legend className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">{title}</legend>
      {field("name", `${title} name`)}
      {field("address", `${title} address`)}
      <div className="grid grid-cols-2 gap-3">
        {field("tax_id", `${title} tax ID`)}
        {field("email", `${title} email`)}
      </div>
    </fieldset>
  );
}

export function InvoiceEditor({
  documentId,
  invoice,
  highlights,
  onDone,
}: {
  documentId: string;
  invoice: Invoice;
  highlights: Highlights;
  onDone: () => void;
}) {
  const [draft, setDraft] = useState<InvoiceDraft>(() => draftFrom(invoice));
  const correct = useCorrectInvoice(documentId);

  const set = <K extends keyof InvoiceDraft>(key: K, value: InvoiceDraft[K]) =>
    setDraft((current) => ({ ...current, [key]: value }));
  const setLine = (index: number, line: LineDraft) =>
    set(
      "line_items",
      draft.line_items.map((current, position) => (position === index ? line : current)),
    );

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    correct.mutate(toInvoiceIn(draft), { onSuccess: onDone });
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <Card>
        <CardHeader title="Invoice" />
        <div className="grid grid-cols-2 gap-3 px-5 py-4 sm:grid-cols-3">
          <Input
            label="Invoice number"
            value={draft.invoice_number}
            severity={highlights.severityOf("invoice_number")}
            onChange={(value) => set("invoice_number", value)}
          />
          <Input
            label="Issued"
            type="date"
            value={draft.issue_date}
            severity={highlights.severityOf("issue_date")}
            onChange={(value) => set("issue_date", value)}
          />
          <Input
            label="Due"
            type="date"
            value={draft.due_date}
            severity={highlights.severityOf("due_date")}
            onChange={(value) => set("due_date", value)}
          />
          <div className="flex flex-col gap-1">
            <label htmlFor="currency" className="text-xs text-muted">
              Currency
            </label>
            <select
              id="currency"
              value={draft.currency}
              onChange={(event) => set("currency", event.target.value as Invoice["currency"])}
              className={INPUT}
            >
              {CURRENCIES.map((currency) => (
                <option key={currency}>{currency}</option>
              ))}
            </select>
          </div>
          <Input
            label="Purchase order"
            value={draft.purchase_order}
            onChange={(value) => set("purchase_order", value)}
          />
        </div>
        <div className="grid gap-6 border-t border-line px-5 py-4 sm:grid-cols-2">
          <PartyFields
            title="Supplier"
            path="supplier"
            party={draft.supplier}
            highlights={highlights}
            onChange={(party) => set("supplier", party)}
          />
          <PartyFields
            title="Customer"
            path="customer"
            party={draft.customer}
            highlights={highlights}
            onChange={(party) => set("customer", party)}
          />
        </div>
      </Card>

      <Card>
        <CardHeader
          title="Lines"
          aside={
            <Button variant="ghost" onClick={() => set("line_items", [...draft.line_items, EMPTY_LINE])}>
              <Plus aria-hidden className="size-4" /> Add line
            </Button>
          }
        />
        <div className="flex flex-col divide-y divide-line">
          {draft.line_items.map((line, index) => {
            const path = `line_items[${index}]`;
            const lineField = (key: keyof LineDraft, label: string, numeric = true) => (
              <Input
                label={label}
                value={line[key]}
                numeric={numeric}
                severity={highlights.severityOf(`${path}.${key}`)}
                onChange={(value) => setLine(index, { ...line, [key]: value })}
              />
            );
            return (
              <div
                key={index}
                className="grid grid-cols-2 items-end gap-3 px-5 py-3 sm:grid-cols-[1fr_5rem_7rem_5rem_8rem_auto]"
              >
                <div className="col-span-2 sm:col-span-1">{lineField("description", `Line ${index + 1}`, false)}</div>
                {lineField("quantity", "Qty")}
                {lineField("unit_price", "Unit price")}
                {lineField("tax_rate", "Tax %")}
                {lineField("amount", "Amount")}
                <Button
                  variant="ghost"
                  aria-label={`Remove line ${index + 1}`}
                  disabled={draft.line_items.length === 1}
                  onClick={() =>
                    set(
                      "line_items",
                      draft.line_items.filter((_, position) => position !== index),
                    )
                  }
                >
                  <Trash2 aria-hidden className="size-4" />
                </Button>
              </div>
            );
          })}
        </div>
        <div className="grid grid-cols-2 gap-3 border-t border-line px-5 py-4 sm:grid-cols-5">
          {(
            [
              ["subtotal", "Subtotal"],
              ["discount", "Discount"],
              ["tax_rate", "Tax rate %"],
              ["tax_total", "Tax"],
              ["total", "Total"],
            ] as const
          ).map(([key, label]) => (
            <Input
              key={key}
              label={label}
              value={draft[key]}
              numeric
              severity={highlights.severityOf(key)}
              onChange={(value) => set(key, value)}
            />
          ))}
        </div>
      </Card>

      {correct.error ? <Alert tone="error">{correct.error.message}</Alert> : null}
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onDone} disabled={correct.isPending}>
          Cancel
        </Button>
        <Button type="submit" disabled={correct.isPending}>
          {correct.isPending ? <Spinner /> : null}
          Save and check again
        </Button>
      </div>
    </form>
  );
}
