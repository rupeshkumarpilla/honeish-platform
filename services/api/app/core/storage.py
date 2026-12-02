"""Object storage abstraction. `local` writes under HONEISH_STORAGE_ROOT (outside the source tree); `s3` targets any
S3-compatible service. Keys are opaque (`public/...` or `private/...`); private objects are only streamed via the API."""

import hashlib
import shutil
from pathlib import Path
from typing import BinaryIO, Protocol

from app.core.config import get_settings


class Storage(Protocol):
    def put(self, key: str, data: BinaryIO) -> tuple[int, str]: ...
    def open(self, key: str) -> BinaryIO: ...
    def exists(self, key: str) -> bool: ...
    def delete(self, key: str) -> None: ...
    def path(self, key: str) -> Path | None: ...


def _safe_key(key: str) -> str:
    if key.startswith("/") or ".." in key.split("/") or "\\" in key:
        raise ValueError("unsafe storage key")
    return key


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, key: str) -> Path:
        target = (self.root / _safe_key(key)).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("unsafe storage key")
        return target

    def put(self, key: str, data: BinaryIO) -> tuple[int, str]:
        target = self.path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        size = 0
        tmp = target.with_suffix(target.suffix + ".part")
        with tmp.open("wb") as out:
            while chunk := data.read(1024 * 1024):
                digest.update(chunk)
                size += len(chunk)
                out.write(chunk)
        tmp.replace(target)
        return size, digest.hexdigest()

    def open(self, key: str) -> BinaryIO:
        return self.path(key).open("rb")

    def exists(self, key: str) -> bool:
        return self.path(key).exists()

    def delete(self, key: str) -> None:
        self.path(key).unlink(missing_ok=True)

    def copy_tree_to(self, dest: Path) -> None:
        shutil.copytree(self.root, dest, dirs_exist_ok=True)


class S3Storage:  # pragma: no cover - exercised only when configured
    def __init__(self) -> None:
        import boto3  # optional dependency: uv sync --extra s3

        s = get_settings()
        self.bucket = s.s3_bucket
        self.client = boto3.client("s3", endpoint_url=s.s3_endpoint_url, region_name=s.s3_region)

    def path(self, key: str) -> None:
        return None

    def put(self, key: str, data: BinaryIO) -> tuple[int, str]:
        body = data.read()
        self.client.put_object(Bucket=self.bucket, Key=_safe_key(key), Body=body)
        return len(body), hashlib.sha256(body).hexdigest()

    def open(self, key: str) -> BinaryIO:
        return self.client.get_object(Bucket=self.bucket, Key=_safe_key(key))["Body"]

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=_safe_key(key))
            return True
        except Exception:  # noqa: BLE001
            return False

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=_safe_key(key))


_storage: Storage | None = None


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        s = get_settings()
        _storage = S3Storage() if s.storage_backend == "s3" else LocalStorage(s.storage_root)
    return _storage


def reset_storage() -> None:
    global _storage
    _storage = None
