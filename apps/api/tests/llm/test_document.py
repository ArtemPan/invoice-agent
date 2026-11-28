import hashlib

from invoice_agent.llm.document import Document


def test_identifies_a_document_by_the_hash_of_its_bytes() -> None:
    document = Document(filename="inv.pdf", content=b"%PDF-1.7 test")

    assert document.sha256 == hashlib.sha256(b"%PDF-1.7 test").hexdigest()
    assert Document(filename="copy.pdf", content=b"%PDF-1.7 test").sha256 == document.sha256
