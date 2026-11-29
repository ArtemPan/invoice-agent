from dataclasses import dataclass
from decimal import Decimal

from invoice_agent.evaluation.ground_truth import SampleCategory

LINE_RATES_PRINTED = {"classic": True, "modern": True, "uk_vat": True, "minimal": False, "us_bill_to": False}


@dataclass(frozen=True)
class SamplePlan:
    category: SampleCategory
    template: str
    region: str
    industry: str
    lines: int
    breakage: str | None = None
    shipping: bool = False
    discount: Decimal | None = None
    follows: str | None = None
    repeats: str | None = None


def regular(
    template: str, region: str, industry: str, lines: int, *, shipping: bool = False, discount: int | None = None
) -> SamplePlan:
    return SamplePlan(
        SampleCategory.REGULAR,
        template,
        region,
        industry,
        lines,
        shipping=shipping,
        discount=Decimal(discount) if discount else None,
    )


PLAN: tuple[SamplePlan, ...] = (
    regular("classic", "uk", "office", 3),
    regular("classic", "uk", "print", 4),
    regular("classic", "ie", "catering", 5, shipping=True),
    regular("classic", "ie", "logistics", 2),
    regular("classic", "uk", "it", 6),
    regular("classic", "uk", "office", 32),
    regular("modern", "fr", "it", 4),
    regular("modern", "nl", "office", 3, shipping=True),
    regular("modern", "de", "print", 5),
    regular("modern", "nl", "catering", 2),
    regular("modern", "fr", "logistics", 6),
    regular("modern", "de", "it", 1),
    regular("minimal", "de", "office", 4),
    regular("minimal", "de", "it", 3),
    regular("minimal", "de", "print", 6, shipping=True),
    regular("minimal", "de", "logistics", 2),
    regular("minimal", "de", "catering", 5),
    regular("minimal", "de", "office", 1),
    regular("us_bill_to", "us", "it", 5),
    regular("us_bill_to", "us", "office", 3, shipping=True),
    regular("us_bill_to", "us", "print", 2),
    regular("us_bill_to", "us", "catering", 6),
    regular("us_bill_to", "us", "logistics", 4),
    regular("us_bill_to", "us", "it", 30),
    regular("uk_vat", "uk", "print", 3),
    regular("uk_vat", "uk", "it", 5),
    regular("uk_vat", "uk", "logistics", 4, shipping=True),
    regular("uk_vat", "uk", "catering", 2),
    regular("uk_vat", "uk", "office", 6),
    regular("uk_vat", "uk", "print", 1),
    SamplePlan(SampleCategory.BROKEN, "classic", "uk", "office", 4, breakage="line_amount"),
    SamplePlan(SampleCategory.BROKEN, "modern", "fr", "it", 3, breakage="subtotal"),
    SamplePlan(SampleCategory.BROKEN, "uk_vat", "uk", "print", 4, breakage="tax"),
    SamplePlan(SampleCategory.BROKEN, "us_bill_to", "us", "logistics", 3, breakage="total"),
    SamplePlan(SampleCategory.SCANNED, "classic", "uk", "catering", 3),
    SamplePlan(SampleCategory.SCANNED, "us_bill_to", "us", "office", 4),
    SamplePlan(SampleCategory.SCANNED, "modern", "nl", "it", 3),
    SamplePlan(SampleCategory.NON_INVOICE, "quote", "uk", "print", 3),
    SamplePlan(SampleCategory.NON_INVOICE, "credit_note", "ie", "office", 2),
    SamplePlan(SampleCategory.NON_INVOICE, "newsletter", "us", "catering", 2),
    regular("classic", "uk", "office", 4, discount=10),
    regular("modern", "nl", "it", 3, discount=5),
    regular("minimal", "de", "print", 4, discount=15),
    regular("us_bill_to", "us", "catering", 3, discount=10),
    SamplePlan(SampleCategory.BROKEN, "uk_vat", "uk", "logistics", 3, breakage="total", discount=Decimal(10)),
    SamplePlan(SampleCategory.REGULAR, "uk_vat", "uk", "print", 3, follows="025"),
    SamplePlan(SampleCategory.SCANNED, "minimal", "de", "office", 4, repeats="013"),
)
