from pathlib import Path

import pytest

from invoice_agent.storage.files import LocalFileStore


async def test_saves_and_loads_bytes(tmp_path: Path) -> None:
    store = LocalFileStore(tmp_path / "documents")

    await store.save("abc123.pdf", b"%PDF-1.7 body")

    assert await store.load("abc123.pdf") == b"%PDF-1.7 body"
    assert [path.name for path in (tmp_path / "documents").iterdir()] == ["abc123.pdf"]


async def test_overwrites_an_existing_file(tmp_path: Path) -> None:
    store = LocalFileStore(tmp_path)
    await store.save("abc123.pdf", b"first")

    await store.save("abc123.pdf", b"second")

    assert await store.load("abc123.pdf") == b"second"


async def test_reports_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        await LocalFileStore(tmp_path).load("missing.pdf")


@pytest.mark.parametrize("key", ["../secrets.env", "nested/file.pdf", ".hidden", ""])
async def test_refuses_keys_that_could_leave_the_storage_folder(tmp_path: Path, key: str) -> None:
    with pytest.raises(ValueError, match="unsafe storage key"):
        await LocalFileStore(tmp_path).save(key, b"x")
