"""Where photos live. The rest of the app only knows FileStorage."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Protocol

import boto3
from fastapi import Depends

from questbank.settings import get_settings

LINK_SECONDS = 300


class FileStorage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...
    def load(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def link(self, key: str) -> str: ...


class LocalDiskStorage:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def _path(self, key: str) -> Path:
        path = (self._root / key).resolve()
        if not path.is_relative_to(self._root):  # stops "../../etc/passwd"
            raise ValueError("bad key")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def load(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def link(self, key: str) -> str:
        return f"/dev/photos/{key}"  # a route that only exists without S3


class S3Storage:
    def __init__(self, client: Any, bucket: str) -> None:
        self._s3 = client  # boto3.client("s3")
        self._bucket = bucket

    def save(self, key: str, data: bytes) -> None:
        self._s3.put_object(
            Bucket=self._bucket, Key=key, Body=data, ContentType="image/jpeg"
        )

    def load(self, key: str) -> bytes:
        body = self._s3.get_object(Bucket=self._bucket, Key=key)["Body"]
        return bytes(body.read())

    def delete(self, key: str) -> None:
        self._s3.delete_object(Bucket=self._bucket, Key=key)

    def link(self, key: str) -> str:
        """A private photo, readable by whoever holds this link for 5 minutes."""
        return str(
            self._s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=LINK_SECONDS,
            )
        )


@lru_cache
def get_storage() -> FileStorage:
    """A folder on your laptop, a private bucket in production."""
    settings = get_settings()
    if settings.photo_bucket:
        return S3Storage(boto3.client("s3"), settings.photo_bucket)
    return LocalDiskStorage(Path(settings.photo_folder))


Storage = Annotated[FileStorage, Depends(get_storage)]
