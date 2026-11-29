import type { Invoice } from "@/api/types";
import { Card, CardHeader } from "@/components/ui/card";
import { cn } from "@/lib/cn";
import { formatMoney, formatQuantity, formatUnitPrice } from "@/lib/format";

import { type Highlights, SEVERITY_STYLES } from "./highlights";

export function LineItems({ invoice, highlights }: { invoice: Invoice; highlights: Highlights }) {
  const cell = (index: number, field: string) => {
    const severity = highlights.severityOf(`line_items[${index}].${field}`);
    return { "data-severity": severity, className: cn("rounded px-1", severity && SEVERITY_STYLES[severity]) };
  };

  return (
    <Card>
      <CardHeader title={`${invoice.line_items.length} ${invoice.line_items.length === 1 ? "line" : "lines"}`} />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[520px] text-sm">
          <thead className="whitespace-nowrap text-xs uppercase tracking-wide text-muted">
            <tr className="border-b border-line">
              <th className="px-5 py-2 text-left font-medium">Description</th>
              <th className="px-2 py-2 text-right font-medium">Qty</th>
              <th className="px-2 py-2 text-right font-medium">Unit price</th>
              <th className="px-2 py-2 text-right font-medium">Tax</th>
              <th className="px-5 py-2 text-right font-medium">Amount</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line whitespace-nowrap font-mono tabular-nums">
            {invoice.line_items.map((line, index) => (
              <tr key={index} className={cn(highlights.lineSeverity(index) && "bg-red-50/40")}>
                <td className="whitespace-normal px-5 py-2.5 font-sans">
                  <span {...cell(index, "description")}>{line.description}</span>
                </td>
                <td className="px-2 py-2.5 text-right">
                  <span {...cell(index, "quantity")}>{formatQuantity(line.quantity)}</span>
                </td>
                <td className="px-2 py-2.5 text-right">
                  <span {...cell(index, "unit_price")}>{formatUnitPrice(line.unit_price)}</span>
                </td>
                <td className="px-2 py-2.5 text-right text-muted">
                  <span {...cell(index, "tax_rate")}>{line.tax_rate ? `${formatQuantity(line.tax_rate)}%` : "-"}</span>
                </td>
                <td className="px-5 py-2.5 text-right">
                  <span {...cell(index, "amount")}>{formatMoney(line.amount, invoice.currency)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Totals invoice={invoice} highlights={highlights} />
    </Card>
  );
}

function Totals({ invoice, highlights }: { invoice: Invoice; highlights: Highlights }) {
  const discount = invoice.discount ? [{ field: "discount", label: "Discount", amount: `-${invoice.discount}` }] : [];
  const rows = [
    { field: "subtotal", label: "Subtotal", amount: invoice.subtotal },
    ...discount,
    {
      field: "tax_total",
      label: invoice.tax_rate ? `Tax (${formatQuantity(invoice.tax_rate)}%)` : "Tax",
      amount: invoice.tax_total,
    },
    { field: "total", label: "Total", amount: invoice.total },
  ];
  return (
    <dl className="flex flex-col items-end gap-1 border-t border-line px-5 py-3 text-sm">
      {rows.map(({ field, label, amount }) => {
        const severity = highlights.severityOf(field);
        return (
          <div key={field} className={cn("flex gap-6", field === "total" && "font-semibold")}>
            <dt className="text-muted">{label}</dt>
            <dd
              data-severity={severity}
              className={cn(
                "min-w-36 rounded px-1 text-right font-mono tabular-nums",
                severity && SEVERITY_STYLES[severity],
              )}
            >
              {formatMoney(amount, invoice.currency)}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
