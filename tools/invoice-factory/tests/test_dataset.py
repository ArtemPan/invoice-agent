import random
from collections import Counter
from datetime import date

from invoice_agent.evaluation.ground_truth import SampleCategory
from invoice_agent.invoices.rules import validate
from invoice_agent.invoices.statuses import DocumentStatus
from invoice_factory.dataset import Sample, build_samples


class HtmlPrinter:
    def pdf(self, html: str) -> bytes:
        return html.encode()

    def scan(self, html: str, rng: random.Random) -> bytes:
        return b"scan:" + html.encode()


def samples() -> list[Sample]:
    return list(build_samples(2026, HtmlPrinter()))


def test_builds_forty_seven_samples_in_four_categories() -> None:
    counts = Counter(sample.ground_truth.category for sample in samples())

    assert counts == {
        SampleCategory.REGULAR: 35,
        SampleCategory.BROKEN: 5,
        SampleCategory.SCANNED: 4,
        SampleCategory.NON_INVOICE: 3,
    }


def test_ground_truth_agrees_with_the_validation_rules() -> None:
    for sample in samples():
        truth = sample.ground_truth
        if truth.invoice is None:
            assert truth.expected_status is DocumentStatus.REJECTED
            continue
        codes = tuple(issue.code for issue in validate(truth.invoice, date(2026, 11, 28)))
        assert codes == truth.expected_issue_codes, truth.sample_id


def test_printed_document_shows_the_amounts_from_the_ground_truth() -> None:
    first = samples()[0]
    assert first.ground_truth.invoice is not None

    html = first.pdf.decode()

    assert first.ground_truth.invoice.invoice_number in html
    assert f"{first.ground_truth.invoice.total:,.2f}" in html


def test_the_same_seed_builds_the_same_documents() -> None:
    assert [sample.pdf for sample in samples()] == [sample.pdf for sample in samples()]


def test_every_expected_party_detail_is_printed_on_the_document() -> None:
    for sample in samples():
        invoice = sample.ground_truth.invoice
        if invoice is None:
            continue
        html = sample.pdf.decode().removeprefix("scan:")
        for value in (invoice.supplier.email, invoice.supplier.tax_id, invoice.customer.tax_id):
            if value is not None:
                assert value in html, (sample.ground_truth.sample_id, value)


def test_discounts_are_printed_and_taken_off_before_tax() -> None:
    discounted = [
        sample for sample in samples() if sample.ground_truth.invoice and sample.ground_truth.invoice.discount
    ]

    assert [sample.ground_truth.sample_id for sample in discounted] == ["041", "042", "043", "044", "045"]
    for sample in discounted:
        invoice = sample.ground_truth.invoice
        assert invoice is not None and invoice.discount is not None
        assert b"Discount" in sample.pdf
        if sample.ground_truth.category is SampleCategory.REGULAR:
            assert invoice.total - invoice.tax_total == invoice.subtotal - invoice.discount


def test_the_totals_rate_is_known_exactly_when_the_lines_show_none() -> None:
    for sample in samples():
        invoice = sample.ground_truth.invoice
        if invoice is None:
            continue
        line_rates = {line.tax_rate for line in invoice.line_items}
        assert (invoice.tax_rate is None) == (line_rates != {None})


def test_a_later_invoice_from_the_same_supplier_charges_more_for_some_items() -> None:
    by_id = {sample.ground_truth.sample_id: sample.ground_truth.invoice for sample in samples()}
    earlier, later = by_id["025"], by_id["046"]
    assert earlier is not None and later is not None

    raised = [
        (before.unit_price, after.unit_price)
        for before, after in zip(earlier.line_items, later.line_items, strict=True)
        if after.unit_price != before.unit_price
    ]

    assert later.supplier == earlier.supplier
    assert later.invoice_number != earlier.invoice_number
    assert later.issue_date > earlier.issue_date
    assert raised and all(after > before for before, after in raised)


def test_a_scanned_copy_repeats_an_earlier_invoice_exactly() -> None:
    by_id = {sample.ground_truth.sample_id: sample for sample in samples()}

    assert by_id["047"].ground_truth.invoice == by_id["013"].ground_truth.invoice
    assert by_id["047"].pdf != by_id["013"].pdf
