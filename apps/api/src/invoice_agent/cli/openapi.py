import json
from pathlib import Path
from typing import Annotated

import typer
from pydantic import SecretStr

from invoice_agent.api.app import create_app
from invoice_agent.config import Settings


def openapi(
    out: Annotated[Path, typer.Option(help="Where to write the schema.")] = Path("apps/web/openapi.json"),
) -> None:
    out.write_text(render_schema())


def render_schema() -> str:
    app = create_app(Settings(gemini_api_key=SecretStr("unused")), start_worker=False)
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"
