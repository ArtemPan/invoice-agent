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


def test_builds_forty_samples_in_four_categories() -> None:
    counts = Counter(sample.ground_truth.category for sample in samples())

    assert counts == {
        SampleCategory.REGULAR: 30,
        SampleCategory.BROKEN: 4,
        SampleCategory.SCANNED: 3,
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
