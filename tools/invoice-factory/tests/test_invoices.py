import random
from datetime import date
from decimal import Decimal
from itertools import product

import pytest

from invoice_agent.invoices.money import round_money
from invoice_agent.invoices.rules import validate
from invoice_factory.catalogue import INDUSTRIES
from invoice_factory.invoices import InvoiceSpec, generate_invoice
from invoice_factory.regions import REGIONS

TODAY = date(2026, 11, 28)


@pytest.mark.parametrize(("region", "industry"), list(product(REGIONS, INDUSTRIES)))
def test_generated_invoices_pass_every_rule(region: str, industry: str) -> None:
    for seed in range(5):
        for line_rates in (True, False):
            spec = InvoiceSpec(REGIONS[region], industry, line_count=6, line_rates_printed=line_rates, shipping=True)
            generated = generate_invoice(random.Random(seed), spec)

            assert validate(generated.invoice, TODAY) == []


def test_the_same_seed_gives_the_same_invoice() -> None:
    spec = InvoiceSpec(REGIONS["de"], "print", line_count=4, line_rates_printed=True)

    first = generate_invoice(random.Random(7), spec)
    second = generate_invoice(random.Random(7), spec)

    assert first == second


def test_lines_show_a_tax_rate_only_when_the_template_prints_it() -> None:
    printed = generate_invoice(random.Random(1), InvoiceSpec(REGIONS["uk"], "it", 3, line_rates_printed=True))
    hidden = generate_invoice(random.Random(1), InvoiceSpec(REGIONS["us"], "it", 3, line_rates_printed=False))

    assert {line.tax_rate for line in printed.invoice.line_items} == {printed.tax_rate}
    assert {line.tax_rate for line in hidden.invoice.line_items} == {None}
    assert hidden.invoice.tax_total > 0


def test_a_discount_comes_off_the_subtotal_before_tax() -> None:
    spec = InvoiceSpec(REGIONS["uk"], "office", 4, line_rates_printed=True, discount_percent=Decimal(10))

    invoice = generate_invoice(random.Random(3), spec).invoice

    assert invoice.discount == round_money(invoice.subtotal / 10)
    assert invoice.total == invoice.taxable_amount + invoice.tax_total
    assert validate(invoice, TODAY) == []
