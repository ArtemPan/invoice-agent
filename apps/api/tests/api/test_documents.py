import uuid

import httpx

from invoice_agent.llm.fake import FakeReader
from tests.api.conftest import ClientFactory
from tests.api.support import upload, wait_until_processed
from tests.factories import invoice_payload

PDF = b"%PDF-1.7 invoice INV-1042"


async def test_accepts_a_pdf_and_queues_it(client: httpx.AsyncClient) -> None:
    response = await client.post("/documents", files=upload(PDF))

    assert response.status_code == 202
    body = response.json()
    assert (body["filename"], body["status"], body["invoice"]) == ("inv-1042.pdf", "queued", None)


async def test_returns_the_existing_document_when_the_same_file_comes_again(client: httpx.AsyncClient) -> None:
    first = await client.post("/documents", files=upload(PDF))

    second = await client.post("/documents", files=upload(PDF, "copy.pdf"))

    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]


async def test_refuses_a_file_that_is_not_a_pdf(client: httpx.AsyncClient) -> None:
    response = await client.post("/documents", files=upload(b"PK\x03\x04", "invoice.docx"))

    assert response.status_code == 415
    assert response.json() == {"error": {"code": "not_a_pdf", "message": "invoice.docx is not a PDF file"}}


async def test_refuses_a_file_over_the_size_limit(client: httpx.AsyncClient) -> None:
    response = await client.post("/documents", files=upload(PDF + b"0" * 1024 * 1024))

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


async def test_asks_for_a_file_when_none_is_sent(client: httpx.AsyncClient) -> None:
    response = await client.post("/documents")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"


async def test_reports_unknown_and_malformed_document_ids(client: httpx.AsyncClient) -> None:
    unknown = await client.get(f"/documents/{uuid.uuid4()}")
    malformed = await client.get("/documents/not-a-uuid")

    assert (unknown.status_code, unknown.json()["error"]["code"]) == (404, "document_not_found")
    assert (malformed.status_code, malformed.json()["error"]["code"]) == (422, "invalid_request")


async def test_extracts_an_uploaded_invoice_in_the_background(make_client: ClientFactory) -> None:
    async with make_client(FakeReader(invoice_payload()), start_worker=True) as client:
        document_id = (await client.post("/documents", files=upload(PDF))).json()["id"]
        body = await wait_until_processed(client, document_id)

    assert body["status"] == "valid"
    invoice = body["invoice"]
    assert (invoice["invoice_number"], invoice["total"], invoice["currency"]) == ("INV-1042", "1440.00", "GBP")
    assert body["usage"] == {"input_tokens": 1000, "output_tokens": 200}
