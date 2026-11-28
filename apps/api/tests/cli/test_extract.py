from pathlib import Path

from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from typer.testing import CliRunner

from invoice_agent.cli.extract import extract_all, results_table
from invoice_agent.cli.main import app
from invoice_agent.cli.runtime import open_runtime
from invoice_agent.config import Settings
from invoice_agent.extraction.schema import ReadPayload
from invoice_agent.invoices.statuses import DocumentKind, DocumentStatus
from invoice_agent.llm.fake import FakeReader
from tests.conftest import TEST_DATABASE_URL
from tests.factories import invoice_payload


def settings(tmp_path: Path) -> Settings:
    return Settings(
        gemini_api_key=SecretStr("unused"), database_url=TEST_DATABASE_URL, storage_dir=tmp_path / "storage"
    )


async def test_extracts_every_pdf_in_a_folder(
    tmp_path: Path, committed_sessions: async_sessionmaker[AsyncSession]
) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    (inbox / "a-invoice.pdf").write_bytes(b"%PDF-invoice")
    (inbox / "b-newsletter.pdf").write_bytes(b"%PDF-newsletter")
    (inbox / "notes.txt").write_text("ignored")
    reader = FakeReader(invoice_payload(), ReadPayload(kind=DocumentKind.OTHER))

    async with open_runtime(settings(tmp_path), reader) as runtime:
        records = await extract_all(inbox, runtime)

    assert [(record.filename, record.status) for record in records] == [
        ("a-invoice.pdf", DocumentStatus.VALID),
        ("b-newsletter.pdf", DocumentStatus.REJECTED),
    ]
    assert results_table(records).row_count == 2


async def test_does_not_read_a_file_twice(tmp_path: Path, committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    pdf = tmp_path / "invoice.pdf"
    pdf.write_bytes(b"%PDF-invoice")
    reader = FakeReader(invoice_payload())

    async with open_runtime(settings(tmp_path), reader) as runtime:
        first = await extract_all(pdf, runtime)
        second = await extract_all(pdf, runtime)

    assert first == second
    assert len(reader.calls) == 1


def test_explains_a_missing_path() -> None:
    result = CliRunner().invoke(app, ["extract", "does/not/exist.pdf"])

    assert result.exit_code == 2
    assert "does not exist" in result.output
