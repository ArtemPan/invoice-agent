import json

from invoice_agent.cli.openapi import render_schema


def test_describes_every_route_the_web_app_calls() -> None:
    schema = json.loads(render_schema())

    assert {"/auth/guest", "/auth/me", "/documents", "/documents/{document_id}/file"} <= set(schema["paths"])
    assert schema["paths"]["/documents/{document_id}/file"]["get"]["responses"]["200"]["content"] == {
        "application/pdf": {}
    }
