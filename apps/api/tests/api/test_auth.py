import httpx

from tests.api.conftest import ClientFactory
from tests.api.support import sign_up, upload

CREDENTIALS = {"email": "ada@example.com", "password": "long enough password"}


async def test_sets_a_session_cookie_that_scripts_cannot_read(anonymous: httpx.AsyncClient) -> None:
    response = await anonymous.post("/auth/register", json=CREDENTIALS)

    cookie = response.headers["set-cookie"].lower()
    assert response.status_code == 201
    assert cookie.startswith("session=")
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "path=/" in cookie


async def test_marks_the_cookie_secure_outside_local_development(make_client: ClientFactory) -> None:
    async with make_client(cookie_secure=True) as client:
        response = await client.post("/auth/guest")

    assert "secure" in response.headers["set-cookie"].lower()


async def test_a_guest_session_shows_the_guest_allowance(anonymous: httpx.AsyncClient) -> None:
    started = await anonymous.post("/auth/guest")
    me = await anonymous.get("/auth/me")

    assert started.status_code == 201
    assert started.json()["kind"] == "guest"
    assert started.json()["expires_at"] is not None
    assert me.json()["uploads"] == {"used": 0, "limit": 3}


async def test_a_guest_who_registers_keeps_their_documents(anonymous: httpx.AsyncClient) -> None:
    await anonymous.post("/auth/guest")
    uploaded = (await anonymous.post("/documents", files=upload(b"%PDF-guest"))).json()

    registered = await anonymous.post("/auth/register", json=CREDENTIALS)
    me = (await anonymous.get("/auth/me")).json()

    assert registered.status_code == 201
    assert (me["user"]["kind"], me["user"]["email"], me["user"]["expires_at"]) == ("member", CREDENTIALS["email"], None)
    assert me["uploads"] == {"used": 1, "limit": 20}
    assert (await anonymous.get(f"/documents/{uploaded['id']}")).status_code == 200


async def test_signs_in_and_out(anonymous: httpx.AsyncClient) -> None:
    await anonymous.post("/auth/register", json=CREDENTIALS)
    await anonymous.post("/auth/logout")
    assert (await anonymous.get("/auth/me")).status_code == 401

    signed_in = await anonymous.post("/auth/login", json={**CREDENTIALS, "email": "ADA@example.com"})

    assert signed_in.status_code == 200
    assert (await anonymous.get("/auth/me")).json()["user"]["email"] == CREDENTIALS["email"]


async def test_explains_why_a_sign_in_or_registration_failed(anonymous: httpx.AsyncClient) -> None:
    await anonymous.post("/auth/register", json=CREDENTIALS)

    wrong_password = await anonymous.post("/auth/login", json={**CREDENTIALS, "password": "not it"})
    taken = await anonymous.post("/auth/register", json=CREDENTIALS)
    short = await anonymous.post("/auth/register", json={"email": "bo@example.com", "password": "short"})
    not_an_email = await anonymous.post("/auth/register", json={"email": "bo", "password": "long enough"})

    assert (wrong_password.status_code, wrong_password.json()["error"]["code"]) == (401, "invalid_credentials")
    assert (taken.status_code, taken.json()["error"]["code"]) == (409, "email_taken")
    assert (short.status_code, short.json()["error"]["code"]) == (422, "invalid_request")
    assert not_an_email.status_code == 422


async def test_refuses_too_many_failed_sign_ins(anonymous: httpx.AsyncClient) -> None:
    await anonymous.post("/auth/register", json=CREDENTIALS)
    for _ in range(10):
        await anonymous.post("/auth/login", json={**CREDENTIALS, "password": "guess"})

    response = await anonymous.post("/auth/login", json=CREDENTIALS)

    assert (response.status_code, response.json()["error"]["code"]) == (429, "too_many_attempts")


async def test_documents_need_a_session(anonymous: httpx.AsyncClient) -> None:
    listed = await anonymous.get("/documents")
    uploaded = await anonymous.post("/documents", files=upload(b"%PDF-x"))
    anonymous.cookies.set("session", "forged")
    forged = await anonymous.get("/invoices")

    for response in (listed, uploaded, forged):
        assert (response.status_code, response.json()["error"]["code"]) == (401, "not_authenticated")


async def test_refuses_changes_sent_from_another_site(anonymous: httpx.AsyncClient) -> None:
    foreign = await anonymous.post("/auth/guest", headers={"Origin": "https://evil.example"})
    allowed = await anonymous.post("/auth/guest", headers={"Origin": "http://localhost:3000"})
    reading = await anonymous.get("/health", headers={"Origin": "https://evil.example"})

    assert (foreign.status_code, foreign.json()["error"]["code"]) == (403, "forbidden_origin")
    assert allowed.status_code == 201
    assert reading.status_code == 200


async def test_users_never_see_each_others_documents(make_client: ClientFactory) -> None:
    async with make_client() as alice, make_client() as bob:
        await sign_up(alice)
        await sign_up(bob)
        document_id = (await alice.post("/documents", files=upload(b"%PDF-alice"))).json()["id"]

        read = await bob.get(f"/documents/{document_id}")
        download = await bob.get(f"/documents/{document_id}/file")
        listed = (await bob.get("/documents")).json()

    assert read.status_code == download.status_code == 404
    assert listed["items"] == []
