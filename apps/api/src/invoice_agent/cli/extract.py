import asyncio
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from invoice_agent.cli.runtime import Runtime, open_runtime
from invoice_agent.config import Settings
from invoice_agent.invoices.errors import DocumentError
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.invoices.service import DocumentService
from invoice_agent.logs import configure_logging


def extract(
    path: Annotated[Path, typer.Argument(exists=True, help="A PDF file or a folder of PDF files.")],
) -> None:
    configure_logging()
    records = asyncio.run(run(path, Settings.model_validate({})))
    Console().print(results_table(records))


async def run(path: Path, settings: Settings) -> list[DocumentRecord]:
    async with open_runtime(settings) as runtime:
        return await extract_all(path, runtime)


async def extract_all(path: Path, runtime: Runtime) -> list[DocumentRecord]:
    return [await extract_one(pdf, runtime) for pdf in pdf_files(path)]


async def extract_one(pdf: Path, runtime: Runtime) -> DocumentRecord:
    async with runtime.sessions() as session:
        service = DocumentService(session, runtime.files, max_upload_bytes=runtime.settings.max_upload_bytes)
        try:
            submission = await service.submit(pdf.name, pdf.read_bytes())
        except DocumentError as error:
            raise typer.BadParameter(str(error)) from error
    if not submission.created:
        return submission.document
    return await runtime.processor.process(submission.document.id)


def pdf_files(path: Path) -> list[Path]:
    return sorted(path.glob("*.pdf")) if path.is_dir() else [path]


def results_table(records: list[DocumentRecord]) -> Table:
    table = Table("File", "Status", "Invoice", "Supplier", "Total", "Issues")
    for record in records:
        invoice = record.invoice
        table.add_row(
            record.filename,
            record.status,
            invoice.invoice_number if invoice else "",
            invoice.supplier.name if invoice else "",
            f"{invoice.total} {invoice.currency}" if invoice else "",
            "; ".join(issue.code for issue in record.issues) or record.error or "",
        )
    return table
