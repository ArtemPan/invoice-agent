import type { Invoice, Party } from "@/api/types";
import { Card, CardHeader } from "@/components/ui/card";
import { formatDate } from "@/lib/format";

import { Field } from "./field";
import type { Highlights } from "./highlights";

export function InvoiceDetails({ invoice, highlights }: { invoice: Invoice; highlights: Highlights }) {
  return (
    <Card>
      <CardHeader
        title={`Invoice ${invoice.invoice_number}`}
        aside={<span className="text-sm text-muted">{invoice.currency}</span>}
      />
      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 px-5 py-4 sm:grid-cols-3">
        <Field label="Issued" severity={highlights.severityOf("issue_date")}>
          {formatDate(invoice.issue_date)}
        </Field>
        <Field label="Due" severity={highlights.severityOf("due_date")}>
          {invoice.due_date ? formatDate(invoice.due_date) : null}
        </Field>
        <Field label="Purchase order" severity={highlights.severityOf("purchase_order")}>
          {invoice.purchase_order}
        </Field>
      </dl>
      <div className="grid gap-6 border-t border-line px-5 py-4 sm:grid-cols-2">
        <PartyDetails title="Supplier" path="supplier" party={invoice.supplier} highlights={highlights} />
        <PartyDetails title="Customer" path="customer" party={invoice.customer} highlights={highlights} />
      </div>
    </Card>
  );
}

function PartyDetails({
  title,
  path,
  party,
  highlights,
}: {
  title: string;
  path: string;
  party: Party;
  highlights: Highlights;
}) {
  return (
    <section>
      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">{title}</h3>
      <dl className="mt-2 flex flex-col gap-2">
        <Field label="Name" severity={highlights.severityOf(`${path}.name`)}>
          <span className="font-medium">{party.name}</span>
        </Field>
        <Field label="Address" severity={highlights.severityOf(`${path}.address`)}>
          {party.address}
        </Field>
        <Field label="Tax ID" severity={highlights.severityOf(`${path}.tax_id`)}>
          {party.tax_id ? <span className="font-mono">{party.tax_id}</span> : null}
        </Field>
        <Field label="Email" severity={highlights.severityOf(`${path}.email`)}>
          {party.email}
        </Field>
      </dl>
    </section>
  );
}
