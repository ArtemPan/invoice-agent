import uuid

import httpx

from invoice_agent.llm.fake import FakeReader
from tests.api.conftest import ClientFactory
from tests.api.support import sign_up, upload, wait_until_processed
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
        await sign_up(client)
        document_id = (await client.post("/documents", files=upload(PDF))).json()["id"]
        body = await wait_until_processed(client, document_id)

    assert body["status"] == "valid"
    invoice = body["invoice"]
    assert (invoice["invoice_number"], invoice["total"], invoice["currency"]) == ("INV-1042", "1440.00", "GBP")
    assert body["usage"] == {"input_tokens": 1000, "output_tokens": 200}


async def test_lists_uploaded_documents_newest_first(client: httpx.AsyncClient) -> None:
    for name in ("first", "second"):
        await client.post("/documents", files=upload(f"%PDF-{name}".encode(), f"{name}.pdf"))

    body = (await client.get("/documents")).json()

    assert [item["filename"] for item in body["items"]] == ["second.pdf", "first.pdf"]
    assert body["items"][0] | {"id": None, "created_at": None} == {
        "id": None,
        "filename": "second.pdf",
        "status": "queued",
        "origin": "upload",
        "created_at": None,
        "processed_at": None,
        "issue_count": 0,
        "invoice": None,
    }


async def test_serves_the_original_pdf_inline(client: httpx.AsyncClient) -> None:
    document_id = (await client.post("/documents", files=upload(PDF, "Rechnung März.pdf"))).json()["id"]

    response = await client.get(f"/documents/{document_id}/file")

    assert response.status_code == 200
    assert response.content == PDF
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == "inline; filename*=UTF-8''Rechnung%20M%C3%A4rz.pdf"


async def test_stops_a_guest_after_the_allowance(make_client: ClientFactory) -> None:
    async with make_client(guest_upload_limit=1) as client:
        await client.post("/auth/guest")
        await client.post("/documents", files=upload(b"%PDF-one"))

        refused = await client.post("/documents", files=upload(b"%PDF-two"))

    assert (refused.status_code, refused.json()["error"]["code"]) == (429, "upload_limit_reached")
    assert "create an account" in refused.json()["error"]["message"]


async def test_stops_everyone_at_the_daily_demo_cap(make_client: ClientFactory) -> None:
    async with make_client(daily_upload_cap=1) as client:
        await sign_up(client)
        await client.post("/documents", files=upload(b"%PDF-one"))

        refused = await client.post("/documents", files=upload(b"%PDF-two"))

    assert (refused.status_code, refused.json()["error"]["code"]) == (429, "demo_limit_reached")


async def test_corrects_approves_and_exports_an_invoice(make_client: ClientFactory) -> None:
    async with make_client(
        FakeReader(invoice_payload(total="1400.00"), invoice_payload(total="1400.00")), start_worker=True
    ) as client:
        await sign_up(client)
        document_id = (await client.post("/documents", files=upload(PDF))).json()["id"]
        processed = await wait_until_processed(client, document_id)
        corrected_invoice = processed["invoice"] | {"total": "1440.00"}

        corrected = await client.put(f"/documents/{document_id}/invoice", json=corrected_invoice)
        approved = await client.post(f"/documents/{document_id}/approve")
        exported = await client.get("/invoices/export.csv", params={"status": "approved"})

    assert processed["status"] == "needs_review"
    assert (corrected.status_code, corrected.json()["status"], corrected.json()["issues"]) == (200, "valid", [])
    assert approved.json()["status"] == "approved"
    assert exported.headers["content-type"] == "text/csv; charset=utf-8"
    assert exported.headers["content-disposition"] == 'attachment; filename="invoices.csv"'
    assert len(exported.text.splitlines()) == 3


async def test_explains_why_a_document_cannot_be_approved_or_corrected(client: httpx.AsyncClient) -> None:
    document_id = (await client.post("/documents", files=upload(PDF))).json()["id"]

    approve = await client.post(f"/documents/{document_id}/approve")
    correct = await client.put(f"/documents/{document_id}/invoice", json={"invoice_number": ""})

    assert (approve.status_code, approve.json()["error"]["code"]) == (409, "document_not_approvable")
    assert (correct.status_code, correct.json()["error"]["code"]) == (422, "invalid_request")


async def test_deletes_a_document_and_lists_price_changes(client: httpx.AsyncClient) -> None:
    document_id = (await client.post("/documents", files=upload(PDF))).json()["id"]

    deleted = await client.delete(f"/documents/{document_id}")
    after = await client.get(f"/documents/{document_id}")
    changes = await client.get("/prices/changes")

    assert deleted.status_code == 204
    assert after.status_code == 404
    assert changes.json() == []
