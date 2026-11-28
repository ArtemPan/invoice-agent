import typer

from invoice_agent.cli.evaluate import evaluate
from invoice_agent.cli.extract import extract
from invoice_agent.cli.openapi import openapi
from invoice_agent.cli.showcase import seed_showcase

app = typer.Typer(no_args_is_help=True, add_completion=False)
app.command(help="Read invoices from PDF files and store the results.")(extract)
app.command(help="Measure extraction accuracy on the generated samples.")(evaluate)
app.command(help="Process the examples every new guest receives.")(seed_showcase)
app.command(help="Write the API schema the web app's types are generated from.")(openapi)


@app.callback()
def root() -> None:
    pass


def main() -> None:
    app()
