import json
from pathlib import Path
from typing import Annotated

import typer

from invoice_factory.dataset import build_samples
from invoice_factory.render import open_printer

DEFAULT_SEED = 2026


def generate(
    out: Annotated[Path, typer.Option(help="Folder for the PDFs and ground truth files.")] = Path("data/samples"),
    seed: Annotated[int, typer.Option(help="Same seed, same samples.")] = DEFAULT_SEED,
) -> None:
    out.mkdir(parents=True, exist_ok=True)
    manifest: list[dict[str, str]] = []
    with open_printer() as printer:
        for sample in build_samples(seed, printer):
            truth = sample.ground_truth
            (out / truth.file).write_bytes(sample.pdf)
            (out / f"{truth.sample_id}.json").write_text(truth.model_dump_json(indent=2) + "\n", encoding="utf-8")
            manifest.append({"sample_id": truth.sample_id, "category": truth.category, "template": truth.template})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    typer.echo(f"wrote {len(manifest)} samples to {out}")


def main() -> None:
    typer.run(generate)
