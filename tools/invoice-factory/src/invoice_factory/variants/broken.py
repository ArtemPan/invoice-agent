from collections.abc import Callable
from dataclasses import dataclass, replace
from decimal import Decimal

from invoice_factory.amounts import tax_for
from invoice_factory.invoices import GeneratedInvoice


@dataclass(frozen=True)
class Breakage:
    name: str
    expected_issue_codes: tuple[str, ...]
    apply: Callable[[GeneratedInvoice], GeneratedInvoice]


def overcharge_one_line(generated: GeneratedInvoice) -> GeneratedInvoice:
    invoice = generated.invoice
    lines = list(invoice.line_items)
    lines[0] = lines[0].model_copy(update={"amount": lines[0].amount + Decimal("10.00")})
    amounts = [line.amount for line in lines]
    subtotal = sum(amounts, start=Decimal(0))
    tax_total = tax_for(amounts, generated.tax_rate, generated.rounding)
    updated = invoice.model_copy(
        update={"line_items": tuple(lines), "subtotal": subtotal, "tax_total": tax_total, "total": subtotal + tax_total}
    )
    return replace(generated, invoice=updated)


def inflate_subtotal(generated: GeneratedInvoice) -> GeneratedInvoice:
    invoice = generated.invoice
    subtotal = invoice.subtotal + Decimal("100.00")
    return replace(
        generated,
        invoice=invoice.model_copy(update={"subtotal": subtotal, "total": invoice.total + Decimal("100.00")}),
    )


def wrong_tax(generated: GeneratedInvoice) -> GeneratedInvoice:
    invoice = generated.invoice
    tax_total = invoice.tax_total + Decimal("5.00")
    return replace(
        generated,
        invoice=invoice.model_copy(update={"tax_total": tax_total, "total": invoice.taxable_amount + tax_total}),
    )


def wrong_total(generated: GeneratedInvoice) -> GeneratedInvoice:
    invoice = generated.invoice
    return replace(generated, invoice=invoice.model_copy(update={"total": invoice.total + Decimal("20.00")}))


BREAKAGES = {
    "line_amount": Breakage("line_amount", ("line_amount_mismatch",), overcharge_one_line),
    "subtotal": Breakage("subtotal", ("subtotal_mismatch",), inflate_subtotal),
    "tax": Breakage("tax", ("tax_mismatch",), wrong_tax),
    "total": Breakage("total", ("total_mismatch",), wrong_total),
}
