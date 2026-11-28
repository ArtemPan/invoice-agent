import random
from datetime import date

import pytest

from invoice_agent.invoices.rules import validate
from invoice_factory.invoices import InvoiceSpec, generate_invoice
from invoice_factory.regions import REGIONS
from invoice_factory.variants.broken import BREAKAGES


@pytest.mark.parametrize("name", list(BREAKAGES))
def test_each_breakage_trips_exactly_the_intended_rule(name: str) -> None:
    breakage = BREAKAGES[name]
    for seed in range(10):
        spec = InvoiceSpec(REGIONS["uk"], "office", line_count=4, line_rates_printed=True)
        broken = breakage.apply(generate_invoice(random.Random(seed), spec))

        codes = tuple(issue.code for issue in validate(broken.invoice, date(2026, 11, 28)))

        assert codes == breakage.expected_issue_codes
