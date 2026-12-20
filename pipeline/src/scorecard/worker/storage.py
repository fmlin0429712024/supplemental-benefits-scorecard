"""One storage interface over a local folder or a GCS bucket.

DATA_ROOT decides which: "gs://bucket[/prefix]" -> GCS, anything else -> local path.
The pipeline only ever talks to this interface.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol


class Storage(Protocol):
    def read_bytes(self, key: str) -> bytes: ...
    def write_bytes(self, key: str, data: bytes) -> None: ...
    def list(self, prefix: str) -> list[str]: ...

    def exists(self, key: str) -> bool: ...
    def create_exclusive(self, key: str, data: bytes) -> bool:
        """Write only if the key does not exist yet. True if this call created it."""
        ...

    def read_text(self, key: str) -> str: ...
    def write_text(self, key: str, text: str) -> None: ...


class _TextMixin:
    def read_text(self, key: str) -> str:
        return self.read_bytes(key).decode("utf-8")

    def write_text(self, key: str, text: str) -> None:
        self.write_bytes(key, text.encode("utf-8"))


class LocalStorage(_TextMixin):
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def _p(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root not in p.parents and p != self.root:
            raise ValueError(f"key escapes data root: {key}")
        return p

    def read_bytes(self, key: str) -> bytes:
        return self._p(key).read_bytes()

    def write_bytes(self, key: str, data: bytes) -> None:
        p = self._p(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def exists(self, key: str) -> bool:
        return self._p(key).is_file()

    def create_exclusive(self, key: str, data: bytes) -> bool:
        p = self._p(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(p, "xb") as f:  # O_EXCL: atomic on a local file system
                f.write(data)
            return True
        except FileExistsError:
            return False

    def list(self, prefix: str) -> list[str]:
        base = self._p(prefix)
        if not base.exists():
            return []
        return sorted(str(p.relative_to(self.root)) for p in base.rglob("*") if p.is_file())


class GcsStorage(_TextMixin):
    def __init__(self, uri: str):
        from google.cloud import storage  # imported only in the cloud

        bucket, _, prefix = uri.removeprefix("gs://").partition("/")
        self.bucket = storage.Client().bucket(bucket)
        self.prefix = prefix.strip("/")

    def _k(self, key: str) -> str:
        return f"{self.prefix}/{key}" if self.prefix else key

    def read_bytes(self, key: str) -> bytes:
        return self.bucket.blob(self._k(key)).download_as_bytes()

    def write_bytes(self, key: str, data: bytes) -> None:
        self.bucket.blob(self._k(key)).upload_from_string(data)

    def exists(self, key: str) -> bool:
        return self.bucket.blob(self._k(key)).exists()

    def create_exclusive(self, key: str, data: bytes) -> bool:
        from google.api_core.exceptions import PreconditionFailed

        try:  # generation 0 = "only if absent": atomic across concurrent writers
            self.bucket.blob(self._k(key)).upload_from_string(data, if_generation_match=0)
            return True
        except PreconditionFailed:
            return False

    def list(self, prefix: str) -> list[str]:
        cut = len(self.prefix) + 1 if self.prefix else 0
        return sorted(b.name[cut:] for b in self.bucket.list_blobs(prefix=self._k(prefix)))


def from_env(data_root: str | None = None) -> Storage:
    root = data_root or os.environ.get("DATA_ROOT", "./data")
    return GcsStorage(root) if root.startswith("gs://") else LocalStorage(root)
