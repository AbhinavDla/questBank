from pathlib import Path

import pytest

from questbank.verification.storage import LocalDiskStorage, S3Storage


def test_disk_round_trip(tmp_path: Path) -> None:
    storage = LocalDiskStorage(tmp_path)
    storage.save("photos/u1/a.jpg", b"jpeg")
    assert storage.load("photos/u1/a.jpg") == b"jpeg"
    storage.delete("photos/u1/a.jpg")
    storage.delete("photos/u1/a.jpg")  # deleting twice is fine


def test_a_key_cannot_escape_the_folder(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        LocalDiskStorage(tmp_path).save("../outside.jpg", b"x")


class FakeS3:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, object]]] = []

    def put_object(self, **kwargs: object) -> None:
        self.calls.append(("put", kwargs))

    def generate_presigned_url(self, name: str, **kwargs: object) -> str:
        self.calls.append((name, kwargs))
        return "https://signed"


def test_s3_links_expire() -> None:
    s3 = FakeS3()
    assert S3Storage(s3, "photos").link("k") == "https://signed"
    assert s3.calls[0][1]["ExpiresIn"] == 300
