import base64
import hashlib
import hmac
import random
from uuid import UUID

import pytest

from neuroctivity.domain.review import MAX_POSITION_MILLISECONDS, ReviewPosition
from neuroctivity.transport import review_cursor
from neuroctivity.transport.review_cursor import (
    CURSOR_LABEL,
    CURSOR_LENGTH,
    CURSOR_SHAPE,
    PAYLOAD_BYTES,
    TAG_BYTES,
    InvalidCursorError,
    ReviewCursors,
    cursor_tag,
)

SECRET = b"k" * 32
OTHER_SECRET = b"o" * 32
CURSORS = ReviewCursors(SECRET)
POSITION = ReviewPosition(1_764_325_800_000, UUID("0b6f7c1e-4a3d-4f2e-9c8b-7a6d5e4f3a21"))
EDGE_POSITIONS = [
    ReviewPosition(0, UUID(int=0)),
    ReviewPosition(MAX_POSITION_MILLISECONDS, UUID(int=2**128 - 1)),
    POSITION,
]


def raw(cursor: str) -> bytes:
    return base64.urlsafe_b64decode(cursor)


def encoded(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode()


@pytest.mark.parametrize("position", EDGE_POSITIONS)
def test_a_cursor_is_52_url_safe_characters_and_reads_back_its_position(position: ReviewPosition) -> None:
    cursor = CURSORS.encode(position)

    assert len(cursor) == CURSOR_LENGTH
    assert CURSOR_SHAPE.fullmatch(cursor)
    assert CURSORS.decode(cursor) == position


def test_random_positions_round_trip() -> None:
    generator = random.Random(46)
    for _ in range(500):
        position = ReviewPosition(
            generator.randrange(MAX_POSITION_MILLISECONDS + 1), UUID(int=generator.getrandbits(128))
        )
        assert CURSORS.decode(CURSORS.encode(position)) == position


def test_the_format_is_version_milliseconds_id_and_a_labelled_truncated_hmac() -> None:
    data = raw(CURSORS.encode(POSITION))
    payload = bytes([1]) + POSITION.created_ms.to_bytes(6, "big") + POSITION.id.bytes
    tag = hmac.new(SECRET, CURSOR_LABEL + payload, hashlib.sha256).digest()[:TAG_BYTES]

    assert data == payload + tag
    assert tag != hmac.new(SECRET, payload, hashlib.sha256).digest()[:TAG_BYTES]


def test_the_cursor_does_not_depend_on_anything_but_the_position_and_the_secret() -> None:
    assert CURSORS.encode(POSITION) == ReviewCursors(SECRET, OTHER_SECRET).encode(POSITION)
    assert CURSORS.encode(POSITION) != ReviewCursors(OTHER_SECRET).encode(POSITION)


@pytest.mark.parametrize("index", range(PAYLOAD_BYTES + TAG_BYTES))
@pytest.mark.parametrize("bit", [0, 7])
def test_flipping_any_bit_of_version_time_id_or_tag_is_rejected(index: int, bit: int) -> None:
    data = bytearray(raw(CURSORS.encode(POSITION)))
    data[index] ^= 1 << bit

    with pytest.raises(InvalidCursorError):
        CURSORS.decode(encoded(bytes(data)))


@pytest.mark.parametrize(
    "position",
    [
        ReviewPosition(POSITION.created_ms + 1, POSITION.id),
        ReviewPosition(POSITION.created_ms - 1, POSITION.id),
        ReviewPosition(POSITION.created_ms, UUID(int=POSITION.id.int + 1)),
    ],
)
def test_a_position_swapped_under_the_original_tag_is_rejected(position: ReviewPosition) -> None:
    tag = raw(CURSORS.encode(POSITION))[PAYLOAD_BYTES:]
    forged = raw(CURSORS.encode(position))[:PAYLOAD_BYTES] + tag

    with pytest.raises(InvalidCursorError):
        CURSORS.decode(encoded(forged))


def test_a_signed_cursor_of_an_unknown_version_is_rejected() -> None:
    payload = bytes([2]) + raw(CURSORS.encode(POSITION))[1:PAYLOAD_BYTES]

    with pytest.raises(InvalidCursorError, match="version"):
        CURSORS.decode(encoded(payload + cursor_tag(SECRET, payload)))


def test_a_cursor_of_another_secret_is_rejected() -> None:
    with pytest.raises(InvalidCursorError, match="signature"):
        CURSORS.decode(ReviewCursors(OTHER_SECRET).encode(POSITION))


def test_the_previous_secret_is_still_read_while_new_cursors_use_the_current_one() -> None:
    rotated = ReviewCursors(OTHER_SECRET, SECRET)
    old_cursor = CURSORS.encode(POSITION)

    assert rotated.decode(old_cursor) == POSITION
    assert rotated.encode(POSITION) == ReviewCursors(OTHER_SECRET).encode(POSITION)
    assert rotated.encode(POSITION) != old_cursor
    with pytest.raises(InvalidCursorError):
        ReviewCursors(OTHER_SECRET).decode(old_cursor)


@pytest.mark.parametrize(
    "cursor",
    [
        "",
        "x",
        "garbage",
        "A" * (CURSOR_LENGTH - 1),
        "A" * (CURSOR_LENGTH + 1),
        "A" * (CURSOR_LENGTH - 4) + "====",
        "A" * (CURSOR_LENGTH - 1) + "=",
        "A" * (CURSOR_LENGTH - 1) + "+",
        "A" * (CURSOR_LENGTH - 1) + "/",
        "A" * (CURSOR_LENGTH - 1) + " ",
        "A" * (CURSOR_LENGTH - 1) + "\n",
        "A" * (CURSOR_LENGTH - 1) + "é",
        " " + "A" * (CURSOR_LENGTH - 1),
        "A" * CURSOR_LENGTH,
    ],
)
def test_a_cursor_of_the_wrong_shape_or_without_a_valid_signature_is_rejected(cursor: str) -> None:
    with pytest.raises(InvalidCursorError):
        CURSORS.decode(cursor)


def test_a_cursor_in_another_letter_case_is_rejected() -> None:
    cursor = CURSORS.encode(POSITION)

    with pytest.raises(InvalidCursorError):
        CURSORS.decode(cursor.swapcase())


def test_a_cursor_ending_in_a_newline_is_rejected_although_a_dollar_would_match_it() -> None:
    with pytest.raises(InvalidCursorError):
        CURSORS.decode(CURSORS.encode(POSITION) + "\n")


def test_the_tag_is_compared_in_constant_time_against_every_key(monkeypatch: pytest.MonkeyPatch) -> None:
    compared: list[tuple[bytes, bytes]] = []

    def recording(left: bytes, right: bytes) -> bool:
        compared.append((left, right))
        return hmac.compare_digest(left, right)

    monkeypatch.setattr(review_cursor, "compare_digest", recording)
    forged = encoded(raw(CURSORS.encode(POSITION))[:PAYLOAD_BYTES] + bytes(TAG_BYTES))

    with pytest.raises(InvalidCursorError):
        ReviewCursors(OTHER_SECRET, SECRET).decode(forged)
    assert [right for _, right in compared] == [bytes(TAG_BYTES), bytes(TAG_BYTES)]

    compared.clear()
    assert CURSORS.decode(CURSORS.encode(POSITION)) == POSITION
    assert len(compared) == 1


@pytest.mark.parametrize("created_ms", [-1, MAX_POSITION_MILLISECONDS + 1])
def test_a_position_outside_six_bytes_of_milliseconds_cannot_exist(created_ms: int) -> None:
    with pytest.raises(ValueError, match="range"):
        ReviewPosition(created_ms, UUID(int=1))
