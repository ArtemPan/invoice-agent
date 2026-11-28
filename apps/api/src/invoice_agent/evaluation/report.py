from datetime import date

from invoice_agent.evaluation.metrics import Metrics, Ratio
from invoice_agent.llm.prompts import PROMPT_VERSION

MAX_MISTAKES_LISTED = 60


def percent(ratio: Ratio) -> str:
    return f"{ratio.share:.1%} ({ratio.hits}/{ratio.total})"


def summary_rows(metrics: Metrics) -> list[tuple[str, str]]:
    cost = f"${metrics.cost_per_100_usd:.2f}" if metrics.cost_per_100_usd is not None else "no list price"
    return [
        ("Fields extracted correctly", percent(metrics.all_fields)),
        ("Invoices with every field correct", percent(metrics.invoices_fully_correct)),
        ("Final status as expected", percent(metrics.status_correct)),
        ("Document type recognised", percent(metrics.kind_correct)),
        ("Broken invoices sent to review", percent(metrics.broken_detected)),
        ("Invoices fixed by the repair step", str(metrics.repaired)),
        ("Technical failures", str(metrics.failed)),
        ("Median model time per document", f"{metrics.median_seconds:.1f} s"),
        ("95th percentile", f"{metrics.p95_seconds:.1f} s"),
        ("Tokens in / out", f"{metrics.usage.input_tokens:,} / {metrics.usage.output_tokens:,}"),
        ("Estimated cost per 100 documents", cost),
    ]


def render_report(metrics: Metrics, *, model: str, model_version: str, run_date: date) -> str:
    lines = [
        f"# Evaluation: {model}",
        "",
        f"Run on {run_date:%d %B %Y} against {metrics.samples} generated documents in `data/samples`, "
        f"model version `{model_version}`, prompt `{PROMPT_VERSION}`.",
        "",
        "| Metric | Result |",
        "| --- | --- |",
        *(f"| {name} | {value} |" for name, value in summary_rows(metrics)),
        "",
        "Cost uses public list prices and is an estimate; the run itself used the free tier.",
        "",
        "## Accuracy by field",
        "",
        "| Field | Correct |",
        "| --- | --- |",
        *(
            f"| `{name}` | {percent(ratio)} |"
            for name, ratio in sorted(metrics.field_accuracy.items(), key=lambda item: (item[1].share, item[0]))
        ),
        "",
        "## Mistakes",
        "",
    ]
    if not metrics.mistakes:
        lines.append("None.")
    else:
        lines += ["| Sample | Field | Expected | Extracted |", "| --- | --- | --- | --- |"]
        lines += [
            f"| {mistake.sample_id} | `{mistake.field}` | {mistake.expected} | {mistake.actual} |"
            for mistake in metrics.mistakes[:MAX_MISTAKES_LISTED]
        ]
        if len(metrics.mistakes) > MAX_MISTAKES_LISTED:
            lines.append(f"\n{len(metrics.mistakes) - MAX_MISTAKES_LISTED} more not shown.")
    return "\n".join(lines) + "\n"
