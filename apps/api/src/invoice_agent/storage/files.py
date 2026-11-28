import asyncio
import os
import re
import tempfile
from pathlib import Path
from typing import Protocol

SAFE_KEY = re.compile(r"^[A-Za-z0-9._-]+$")


class FileStore(Protocol):
    async def save(self, key: str, content: bytes) -> None: ...

    async def load(self, key: str) -> bytes: ...


class LocalFileStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    async def save(self, key: str, content: bytes) -> None:
        await asyncio.to_thread(self._write, self._path(key), content)

    async def load(self, key: str) -> bytes:
        return await asyncio.to_thread(self._path(key).read_bytes)

    def _path(self, key: str) -> Path:
        if not SAFE_KEY.match(key) or key.startswith("."):
            raise ValueError(f"unsafe storage key {key!r}")
        return self._root / key

    def _write(self, path: Path, content: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
            temporary.write(content)
        os.replace(temporary.name, path)
