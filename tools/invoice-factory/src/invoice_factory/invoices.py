import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from invoice_agent.invoices.models import Invoice, LineItem
from invoice_agent.invoices.money import round_money
from invoice_factory.amounts import TaxRounding, tax_for
from invoice_factory.catalogue import INDUSTRIES, CatalogueItem
from invoice_factory.parties import make_supplier, pick_customer
from invoice_factory.regions import US_SALES_TAX_RATES, Region

FIRST_ISSUE_DATE = date(2026, 10, 1)
ISSUE_WINDOW_DAYS = 50
LAST_FOLLOW_UP_DATE = date(2026, 11, 25)
PRICE_RISES = (Decimal("1.08"), Decimal("1.12"), Decimal("1.15"))
PAYMENT_TERMS_DAYS = (14, 30, 45)


@dataclass(frozen=True)
class InvoiceSpec:
    region: Region
    industry: str
    line_count: int
    line_rates_printed: bool
    shipping: bool = False
    discount_percent: Decimal | None = None


@dataclass(frozen=True)
class GeneratedInvoice:
    invoice: Invoice
    tax_rate: Decimal
    rounding: TaxRounding
    line_rates_printed: bool


def generate_invoice(rng: random.Random, spec: InvoiceSpec) -> GeneratedInvoice:
    rate = spec.region.vat_rate if spec.region.vat_rate is not None else rng.choice(US_SALES_TAX_RATES)
    rounding = rng.choice(list(TaxRounding)) if spec.line_rates_printed else TaxRounding.ONCE
    lines = [make_line(rng, rng.choice(INDUSTRIES[spec.industry])) for _ in range(spec.line_count)]
    if spec.shipping:
        lines.append(delivery_line(rng))
    printed_rate = rate if spec.line_rates_printed else None
    lines = [line.model_copy(update={"tax_rate": printed_rate}) for line in lines]

    issue_date = FIRST_ISSUE_DATE + timedelta(days=rng.randrange(ISSUE_WINDOW_DAYS))
    due_in = rng.choice((*PAYMENT_TERMS_DAYS, None))
    invoice = with_totals(
        Invoice(
            invoice_number=invoice_number(rng, issue_date),
            issue_date=issue_date,
            due_date=issue_date + timedelta(days=due_in) if due_in else None,
            currency=spec.region.currency,
            purchase_order=f"PO-{rng.randint(10_000, 99_999)}" if rng.random() < 0.4 else None,
            supplier=make_supplier(rng, spec.region),
            customer=pick_customer(rng),
            line_items=tuple(lines),
            subtotal=Decimal(0),
            tax_rate=None if spec.line_rates_printed else rate,
            tax_total=Decimal(0),
            total=Decimal(0),
        ),
        rate,
        rounding,
        spec.discount_percent,
    )
    return GeneratedInvoice(invoice, rate, rounding, spec.line_rates_printed)


def with_totals(
    invoice: Invoice, rate: Decimal, rounding: TaxRounding, discount_percent: Decimal | None = None
) -> Invoice:
    amounts = [line.amount for line in invoice.line_items]
    subtotal = sum(amounts, start=Decimal(0))
    discount = round_money(subtotal * discount_percent / 100) if discount_percent else None
    taxable = subtotal - (discount or Decimal(0))
    taxed_amounts = [amount * taxable / subtotal for amount in amounts] if discount else amounts
    tax_total = tax_for(taxed_amounts, rate, rounding)
    return invoice.model_copy(
        update={"subtotal": subtotal, "discount": discount, "tax_total": tax_total, "total": taxable + tax_total}
    )


def make_line(rng: random.Random, item: CatalogueItem) -> LineItem:
    if item.hourly:
        quantity = Decimal(rng.randint(2, item.max_quantity * 2)) / 2
    else:
        quantity = Decimal(rng.randint(1, item.max_quantity))
    cents = rng.randint(int(item.min_price * 100), int(item.max_price * 100))
    unit_price = Decimal(cents) / 100
    return LineItem(
        description=item.description,
        quantity=quantity,
        unit_price=unit_price,
        amount=round_money(quantity * unit_price),
    )


def delivery_line(rng: random.Random) -> LineItem:
    price = Decimal(rng.randint(950, 4500)) / 100
    return LineItem(description="Delivery", quantity=Decimal(1), unit_price=price, amount=price)


def invoice_number(rng: random.Random, issue_date: date) -> str:
    sequence = rng.randint(100, 9999)
    patterns = (
        f"INV-{issue_date.year}-{sequence:04d}",
        f"{rng.choice('ABCDEFGHJK')}{sequence:05d}",
        f"{sequence}/{issue_date.month:02d}/{issue_date.year}",
        f"{issue_date:%y%m}-{sequence}",
    )
    return rng.choice(patterns)


def follow_up(rng: random.Random, earlier: GeneratedInvoice) -> GeneratedInvoice:
    invoice = earlier.invoice
    raised = set(rng.sample(range(len(invoice.line_items)), k=min(2, len(invoice.line_items))))
    lines = [
        line.model_copy(update={"unit_price": price, "amount": round_money(line.quantity * price)})
        for index, line in enumerate(invoice.line_items)
        for price in [round_money(line.unit_price * rng.choice(PRICE_RISES)) if index in raised else line.unit_price]
    ]
    issue_date = min(invoice.issue_date + timedelta(days=rng.randint(14, 28)), LAST_FOLLOW_UP_DATE)
    terms = invoice.due_date - invoice.issue_date if invoice.due_date else None
    later = invoice.model_copy(
        update={
            "invoice_number": invoice_number(rng, issue_date),
            "issue_date": issue_date,
            "due_date": issue_date + terms if terms else None,
            "purchase_order": None,
            "line_items": tuple(lines),
        }
    )
    return GeneratedInvoice(
        with_totals(later, earlier.tax_rate, earlier.rounding),
        earlier.tax_rate,
        earlier.rounding,
        earlier.line_rates_printed,
    )
