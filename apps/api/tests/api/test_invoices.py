import httpx

from invoice_agent.llm.fake import FakeReader
from tests.api.conftest import ClientFactory
from tests.api.support import sign_up, upload, wait_until_processed
from tests.factories import invoice_payload


async def test_lists_extracted_invoices_and_filters_by_status(make_client: ClientFactory) -> None:
    reader = FakeReader(
        invoice_payload(),
        invoice_payload(invoice_number="INV-2001", total="1400.00"),
        invoice_payload(invoice_number="INV-2001", total="1400.00"),
    )
    async with make_client(reader, start_worker=True) as client:
        await sign_up(client)
        for name in ("clean", "broken"):
            document = (await client.post("/documents", files=upload(f"%PDF-{name}".encode(), f"{name}.pdf"))).json()
            await wait_until_processed(client, document["id"])

        everything = (await client.get("/invoices")).json()
        needs_review = (await client.get("/invoices", params={"status": "needs_review"})).json()

    assert [item["invoice_number"] for item in everything["items"]] == ["INV-2001", "INV-1042"]
    assert [item["invoice_number"] for item in needs_review["items"]] == ["INV-2001"]
    assert needs_review["items"][0]["total"] == "1400.00"


async def test_refuses_a_cursor_it_did_not_issue(client: httpx.AsyncClient) -> None:
    response = await client.get("/invoices", params={"cursor": "made-up"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_cursor"


async def test_validates_query_parameters(client: httpx.AsyncClient) -> None:
    response = await client.get("/invoices", params={"limit": 0, "status": "paid"})

    assert response.status_code == 422
    assert "limit" in response.json()["error"]["message"]


async def test_answers_liveness_checks_without_touching_the_database(anonymous: httpx.AsyncClient) -> None:
    response = await anonymous.get("/live")
    probe = await anonymous.head("/live")

    assert response.json() == {"status": "ok"}
    assert probe.status_code == 200


async def test_reports_healthy_when_the_database_answers(anonymous: httpx.AsyncClient) -> None:
    response = await anonymous.get("/health")

    assert response.json() == {"status": "ok"}
