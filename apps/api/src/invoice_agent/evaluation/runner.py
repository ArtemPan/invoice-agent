import asyncio
from datetime import date
from pathlib import Path

from invoice_agent.evaluation.cache import CachingReader
from invoice_agent.evaluation.ground_truth import GroundTruth, load_ground_truth
from invoice_agent.evaluation.metrics import SampleOutcome
from invoice_agent.extraction.pipeline import ExtractionPipeline
from invoice_agent.llm.document import Document


async def run_evaluation(
    samples_dir: Path, reader: CachingReader, today: date, concurrency: int = 2
) -> list[SampleOutcome]:
    pipeline = ExtractionPipeline(reader)
    slots = asyncio.Semaphore(concurrency)

    async def evaluate(truth: GroundTruth) -> SampleOutcome:
        document = Document(filename=truth.file, content=(samples_dir / truth.file).read_bytes())
        async with slots:
            result = await pipeline.run(document, today)
        return SampleOutcome(
            truth=truth,
            status=result.status,
            kind=result.payload.kind if result.payload else None,
            issue_codes=tuple(issue.code for issue in result.issues),
            invoice=result.invoice,
            attempts=result.attempts,
            seconds=reader.seconds_for(document),
            usage=result.usage,
            error=result.error,
            model_version=result.model_version,
        )

    return list(await asyncio.gather(*(evaluate(truth) for truth in load_ground_truth(samples_dir))))
