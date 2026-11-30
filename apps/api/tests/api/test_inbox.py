import httpx

from tests.api.conftest import ClientFactory
from tests.api.support import sign_up
from tests.mail.support import MAILBOX, FakeMailbox, mail


async def test_reports_mail_as_switched_off_without_a_mailbox(client: httpx.AsyncClient) -> None:
    response = await client.get("/inbox")

    assert response.json() == {"enabled": False, "address": None, "checked_at": None, "messages": []}


async def test_gives_each_user_a_steady_address_and_takes_their_mail(make_client: ClientFactory) -> None:
    mailbox = FakeMailbox()
    async with make_client(mailbox=mailbox, mailbox_address=MAILBOX) as client:
        await sign_up(client)
        first = (await client.get("/inbox")).json()
        again = (await client.get("/inbox")).json()
        mailbox.waiting = FakeMailbox(mail(first["address"])).waiting

        checked = (await client.post("/inbox/check")).json()
        documents = (await client.get("/documents")).json()["items"]

    assert first["enabled"] is True
    assert first["address"].startswith("invoice.agent.artem+")
    assert first["address"] == again["address"]
    assert [message["outcome"] for message in checked["messages"]] == ["1 PDF queued"]
    assert checked["checked_at"] is not None
    assert [(document["filename"], document["origin"]) for document in documents] == [("inv-1042.pdf", "email")]


async def test_one_user_never_sees_anothers_address(make_client: ClientFactory) -> None:
    async with (
        make_client(mailbox=FakeMailbox(), mailbox_address=MAILBOX) as alice,
        make_client(mailbox=FakeMailbox(), mailbox_address=MAILBOX) as bob,
    ):
        await sign_up(alice)
        await sign_up(bob)

        assert (await alice.get("/inbox")).json()["address"] != (await bob.get("/inbox")).json()["address"]
