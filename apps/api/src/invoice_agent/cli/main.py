import typer

from invoice_agent.cli.evaluate import evaluate
from invoice_agent.cli.extract import extract

app = typer.Typer(no_args_is_help=True, add_completion=False)
app.command(help="Read invoices from PDF files and store the results.")(extract)
app.command(help="Measure extraction accuracy on the generated samples.")(evaluate)


@app.callback()
def root() -> None:
    pass


def main() -> None:
    app()
