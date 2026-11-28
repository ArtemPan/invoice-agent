import asyncio
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from invoice_agent.accounts.users import SHOWCASE_USER_ID
from invoice_agent.cli.extract import extract_one, results_table
from invoice_agent.cli.runtime import Runtime, open_runtime
from invoice_agent.config import Settings
from invoice_agent.invoices.records import DocumentRecord
from invoice_agent.logs import configure_logging

SHOWCASE_SAMPLES = ("038", "036", "013", "019", "025", "031", "034")


def seed_showcase(
    samples: Annotated[Path, typer.Option(exists=True, file_okay=False, help="The generated samples folder.")] = Path(
        "data/samples"
    ),
) -> None:
    configure_logging()
    records = asyncio.run(run(samples, Settings.model_validate({})))
    Console().print(results_table(records))


async def run(samples: Path, settings: Settings) -> list[DocumentRecord]:
    async with open_runtime(settings) as runtime:
        return await seed(samples, runtime)


async def seed(samples: Path, runtime: Runtime) -> list[DocumentRecord]:
    owner = await runtime.user(SHOWCASE_USER_ID)
    return [await extract_one(samples / f"{sample}.pdf", runtime, owner) for sample in SHOWCASE_SAMPLES]
