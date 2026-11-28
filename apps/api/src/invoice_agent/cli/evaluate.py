import asyncio
from datetime import date
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from invoice_agent.config import Settings
from invoice_agent.evaluation.cache import CachingReader
from invoice_agent.evaluation.metrics import summarise
from invoice_agent.evaluation.report import render_report, summary_rows
from invoice_agent.evaluation.runner import run_evaluation
from invoice_agent.llm.gemini import create_gemini_reader
from invoice_agent.llm.throttle import ThrottledReader
from invoice_agent.logs import configure_logging


def evaluate(
    model: Annotated[str | None, typer.Option(help="Gemini model to evaluate.")] = None,
    samples: Annotated[Path, typer.Option(exists=True, file_okay=False)] = Path("data/samples"),
    out: Annotated[Path, typer.Option(file_okay=False)] = Path("docs/evaluation"),
    cache: Annotated[Path, typer.Option(file_okay=False)] = Path(".cache/evaluation"),
    requests_per_minute: Annotated[int, typer.Option(min=1)] = 10,
) -> None:
    configure_logging()
    settings = Settings.model_validate({})
    model_name = model or settings.gemini_model
    reader = CachingReader(
        ThrottledReader(
            create_gemini_reader(settings.model_copy(update={"gemini_model": model_name})), requests_per_minute
        ),
        cache,
        model_name,
    )

    outcomes = asyncio.run(run_evaluation(samples, reader, date.today()))
    metrics = summarise(outcomes, model_name)
    model_version = next((outcome.model_version for outcome in outcomes if outcome.model_version), model_name)
    report = render_report(metrics, model=model_name, model_version=model_version, run_date=date.today())

    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{date.today():%Y-%m-%d}-{model_name}.md"
    path.write_text(report, encoding="utf-8")

    table = Table("Metric", "Result", title=model_name)
    for name, value in summary_rows(metrics):
        table.add_row(name, value)
    Console().print(table)
    typer.echo(f"{reader.misses} calls to Gemini, report written to {path}")
