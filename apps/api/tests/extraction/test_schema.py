import json

from invoice_agent.extraction.schema import ReadPayload


def test_model_is_never_asked_for_floating_point_numbers() -> None:
    schema = json.dumps(ReadPayload.model_json_schema())

    assert '"number"' not in schema
    assert '"integer"' not in schema
