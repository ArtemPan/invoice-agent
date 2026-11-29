import random
from collections.abc import Iterator
from dataclasses import dataclass

from faker import Faker

from invoice_agent.evaluation.ground_truth import GroundTruth, SampleCategory
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus
from invoice_factory.invoices import GeneratedInvoice, InvoiceSpec, follow_up, generate_invoice
from invoice_factory.plan import LINE_RATES_PRINTED, PLAN, SamplePlan
from invoice_factory.regions import REGIONS
from invoice_factory.render import DocumentPrinter, render_html
from invoice_factory.variants.broken import BREAKAGES

STYLE_FOR_NON_INVOICES = "classic"
NON_INVOICE_KINDS = {
    "quote": DocumentKind.OTHER,
    "credit_note": DocumentKind.CREDIT_NOTE,
    "newsletter": DocumentKind.OTHER,
}


@dataclass(frozen=True)
class Sample:
    ground_truth: GroundTruth
    pdf: bytes


def build_samples(seed: int, printer: DocumentPrinter) -> Iterator[Sample]:
    generated: dict[str, GeneratedInvoice] = {}
    for number, plan in enumerate(PLAN, start=1):
        rng = random.Random(f"{seed}-{number}")
        yield build_sample(f"{number:03d}", plan, rng, printer, generated)


def invoice_for(plan: SamplePlan, rng: random.Random, earlier: dict[str, GeneratedInvoice]) -> GeneratedInvoice:
    if plan.repeats is not None:
        return earlier[plan.repeats]
    if plan.follows is not None:
        return follow_up(rng, earlier[plan.follows])
    line_rates = LINE_RATES_PRINTED[plan.template]
    spec = InvoiceSpec(REGIONS[plan.region], plan.industry, plan.lines, line_rates, plan.shipping, plan.discount)
    return generate_invoice(rng, spec)


def build_sample(
    sample_id: str,
    plan: SamplePlan,
    rng: random.Random,
    printer: DocumentPrinter,
    earlier: dict[str, GeneratedInvoice],
) -> Sample:
    if plan.category is SampleCategory.NON_INVOICE:
        return non_invoice(sample_id, plan, rng, printer)

    line_rates = LINE_RATES_PRINTED[plan.template]
    generated = invoice_for(plan, rng, earlier)
    expected_codes: tuple[str, ...] = ()
    if plan.breakage is not None:
        breakage = BREAKAGES[plan.breakage]
        generated = breakage.apply(generated)
        expected_codes = breakage.expected_issue_codes

    html = render_html(
        plan.template, generated.invoice, style=plan.template, tax_rate=generated.tax_rate, line_rates=line_rates
    )
    earlier[sample_id] = generated
    pdf = printer.scan(html, rng) if plan.category is SampleCategory.SCANNED else printer.pdf(html)
    truth = GroundTruth(
        sample_id=sample_id,
        file=f"{sample_id}.pdf",
        category=plan.category,
        template=plan.template,
        expected_kind=DocumentKind.INVOICE,
        expected_status=DocumentStatus.NEEDS_REVIEW if expected_codes else DocumentStatus.VALID,
        expected_issue_codes=expected_codes,
        invoice=generated.invoice,
    )
    return Sample(truth, pdf)


def non_invoice(sample_id: str, plan: SamplePlan, rng: random.Random, printer: DocumentPrinter) -> Sample:
    spec = InvoiceSpec(REGIONS[plan.region], plan.industry, plan.lines, line_rates_printed=True)
    generated = generate_invoice(rng, spec)
    fake = Faker("en_GB")
    fake.seed_instance(rng.randrange(2**32))
    html = render_html(
        plan.template,
        generated.invoice,
        style=STYLE_FOR_NON_INVOICES,
        tax_rate=generated.tax_rate,
        line_rates=True,
        paragraphs=[fake.paragraph(nb_sentences=5) for _ in range(3)],
    )
    truth = GroundTruth(
        sample_id=sample_id,
        file=f"{sample_id}.pdf",
        category=plan.category,
        template=plan.template,
        expected_kind=NON_INVOICE_KINDS[plan.template],
        expected_status=DocumentStatus.REJECTED,
    )
    return Sample(truth, printer.pdf(html))
