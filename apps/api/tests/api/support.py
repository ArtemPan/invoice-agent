import asyncio
import uuid
from typing import Any

import httpx

PENDING = {"queued", "processing"}


def upload(content: bytes, filename: str = "inv-1042.pdf") -> dict[str, tuple[str, bytes, str]]:
    return {"file": (filename, content, "application/pdf")}


async def wait_until_processed(client: httpx.AsyncClient, document_id: str) -> dict[str, Any]:
    for _ in range(50):
        body: dict[str, Any] = (await client.get(f"/documents/{document_id}")).json()
        if body["status"] not in PENDING:
            return body
        await asyncio.sleep(0.1)
    raise AssertionError(f"document {document_id} was not processed in time")


async def sign_up(client: httpx.AsyncClient, email: str | None = None) -> dict[str, Any]:
    address = email or f"{uuid.uuid4().hex[:12]}@example.com"
    response = await client.post("/auth/register", json={"email": address, "password": "long enough password"})
    assert response.status_code == 201, response.text
    return response.json()
