import statistics
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from invoice_agent.evaluation.compare import FieldCheck, compare_invoice
from invoice_agent.evaluation.ground_truth import GroundTruth, SampleCategory
from invoice_agent.evaluation.pricing import price_for
from invoice_agent.invoices.models import Invoice
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus
from invoice_agent.llm.reader import TokenUsage


@dataclass(frozen=True)
class SampleOutcome:
    truth: GroundTruth
    status: DocumentStatus
    kind: DocumentKind | None
    issue_codes: tuple[str, ...]
    invoice: Invoice | None
    attempts: int
    seconds: float
    usage: TokenUsage
    error: str | None = None
    model_version: str | None = None


@dataclass(frozen=True)
class Ratio:
    hits: int
    total: int

    @property
    def share(self) -> float:
        return self.hits / self.total if self.total else 0.0


@dataclass(frozen=True)
class Mistake:
    sample_id: str
    field: str
    expected: str
    actual: str


@dataclass(frozen=True)
class Metrics:
    samples: int
    field_accuracy: dict[str, Ratio]
    all_fields: Ratio
    invoices_fully_correct: Ratio
    status_correct: Ratio
    kind_correct: Ratio
    broken_detected: Ratio
    repaired: int
    failed: int
    median_seconds: float
    p95_seconds: float
    usage: TokenUsage
    cost_per_100_usd: Decimal | None
    mistakes: list[Mistake] = field(default_factory=list[Mistake])


def summarise(outcomes: Sequence[SampleOutcome], model: str) -> Metrics:
    per_field: dict[str, list[bool]] = defaultdict(list)
    mistakes: list[Mistake] = []
    fully_correct: list[bool] = []
    for outcome in outcomes:
        if outcome.truth.invoice is None:
            continue
        checks = compare_invoice(outcome.truth.invoice, outcome.invoice)
        for check in checks:
            per_field[check.field].append(check.correct)
        mistakes.extend(as_mistake(outcome.truth.sample_id, check) for check in checks if not check.correct)
        fully_correct.append(all(check.correct for check in checks))

    broken = [outcome for outcome in outcomes if outcome.truth.category is SampleCategory.BROKEN]
    usage = sum((outcome.usage for outcome in outcomes), start=TokenUsage())
    seconds = sorted(outcome.seconds for outcome in outcomes)
    price = price_for(model)
    every_check = [correct for results in per_field.values() for correct in results]
    return Metrics(
        samples=len(outcomes),
        field_accuracy={name: ratio(results) for name, results in per_field.items()},
        all_fields=ratio(every_check),
        invoices_fully_correct=ratio(fully_correct),
        status_correct=ratio([outcome.status is outcome.truth.expected_status for outcome in outcomes]),
        kind_correct=ratio([outcome.kind is outcome.truth.expected_kind for outcome in outcomes]),
        broken_detected=ratio([detected(outcome) for outcome in broken]),
        repaired=sum(1 for outcome in outcomes if outcome.attempts > 1 and outcome.status is DocumentStatus.VALID),
        failed=sum(1 for outcome in outcomes if outcome.status is DocumentStatus.FAILED),
        median_seconds=statistics.median(seconds) if seconds else 0.0,
        p95_seconds=percentile(seconds, 0.95),
        usage=usage,
        cost_per_100_usd=price.cost(usage) * 100 / len(outcomes) if price and outcomes else None,
        mistakes=mistakes,
    )


def detected(outcome: SampleOutcome) -> bool:
    expected = set(outcome.truth.expected_issue_codes)
    return outcome.status is DocumentStatus.NEEDS_REVIEW and expected <= set(outcome.issue_codes)


def ratio(results: Sequence[bool]) -> Ratio:
    return Ratio(sum(results), len(results))


def percentile(sorted_values: Sequence[float], share: float) -> float:
    if not sorted_values:
        return 0.0
    index = min(len(sorted_values) - 1, round(share * (len(sorted_values) - 1)))
    return sorted_values[index]


def as_mistake(sample_id: str, check: FieldCheck) -> Mistake:
    return Mistake(sample_id, check.field, str(check.expected), str(check.actual))
