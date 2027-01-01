import io
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from PIL import Image

from questbank.verification.domain import Status
from questbank.verification.photo import (
    BadPhoto,
    Challenge,
    MealVerdict,
    PhotoVerdict,
    PhotoVerifier,
    Place,
    clean_photo,
    distance_m,
    too_far,
)

NOW = datetime(2027, 1, 20, 9, tzinfo=UTC)
ME, GYM = uuid4(), uuid4()


def test_a_fresh_code_is_accepted_in_any_case() -> None:
    challenge = Challenge.issue(ME, GYM, NOW)
    assert challenge.problem(ME, GYM, challenge.code.lower(), NOW) is None


def test_every_way_a_code_can_be_refused() -> None:
    c = Challenge.issue(ME, GYM, NOW)
    assert c.problem(uuid4(), GYM, c.code, NOW) == "not_found"
    assert c.problem(ME, uuid4(), c.code, NOW) == "not_found"
    assert c.problem(ME, GYM, "0000", NOW) == "code_wrong"
    assert c.problem(ME, GYM, c.code, NOW + timedelta(minutes=2)) == "code_expired"
    c.used_at = NOW
    assert c.problem(ME, GYM, c.code, NOW) == "code_used"


def test_distance() -> None:
    assert distance_m(37.0, -122.0, 37.0, -122.0) == 0
    one_degree_north = distance_m(37.0, -122.0, 38.0, -122.0)
    assert one_degree_north == pytest.approx(111_195, abs=10)


def test_a_phone_may_be_a_little_wrong() -> None:
    gym = Place(37.7749, -122.4194)
    assert too_far(gym, Place(37.7759, -122.4194)) is None  # 111 m
    assert too_far(gym, Place(37.7929, -122.4194)) == (
        "You're not at your calibrated spot (2.0 km away)"
    )


def photo_with_gps() -> bytes:
    exif = Image.Exif()
    exif.get_ifd(0x8825)[2] = (37.0, 46.0, 30.0)  # GPSLatitude
    exif[0x010F] = "PhoneMaker"
    out = io.BytesIO()
    Image.new("RGB", (3000, 2000), "red").save(out, "JPEG", exif=exif)
    return out.getvalue()


def test_metadata_is_gone_and_the_photo_is_smaller() -> None:
    raw = photo_with_gps()
    assert b"PhoneMaker" in raw  # the test photo really had metadata
    with Image.open(io.BytesIO(clean_photo(raw))) as cleaned:
        assert not cleaned.getexif()
        assert max(cleaned.size) == 1280


@pytest.mark.parametrize("raw", [b"", b"%PDF-1.7", b"<script>", b"GIF89a"])
def test_only_real_photos_get_in(raw: bytes) -> None:
    with pytest.raises(BadPhoto):
        clean_photo(raw)


class FakeJudge:
    def __init__(self, verdict: PhotoVerdict) -> None:
        self._verdict = verdict

    def judge(
        self, reference: bytes, photo: bytes, challenge: Challenge
    ) -> PhotoVerdict:
        return self._verdict

    def judge_meal(self, photo: bytes, challenge: Challenge) -> MealVerdict:
        raise NotImplementedError


GOOD = PhotoVerdict(
    same_place=True,
    code_visible=True,
    instruction_followed=True,
    looks_like_a_screen_or_print=False,
    confidence=0.95,
    reason="Same door and sign",
)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({}, Status.ACCEPTED),
        ({"same_place": False}, Status.REJECTED),
        ({"code_visible": False}, Status.REJECTED),
        ({"instruction_followed": False}, Status.REJECTED),
        ({"looks_like_a_screen_or_print": True}, Status.REJECTED),
        ({"confidence": 0.5}, Status.REJECTED),
    ],
)
def test_our_code_makes_the_decision(change: dict[str, bool], expected: Status) -> None:
    judge = FakeJudge(GOOD.model_copy(update=change))
    challenge = Challenge.issue(ME, GYM, NOW)
    assert PhotoVerifier(judge).verify(b"", b"", challenge).status is expected
