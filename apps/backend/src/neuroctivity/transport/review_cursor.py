import base64
import hashlib
import hmac
import re
from dataclasses import dataclass
from hmac import compare_digest
from typing import Final
from uuid import UUID

from neuroctivity.domain.review import ReviewPosition

CURSOR_VERSION = 1
CURSOR_LABEL = b"neuroctivity/review-cursor/v1"
VERSION_BYTES = 1
CREATED_BYTES = 6
ID_BYTES = 16
TAG_BYTES = 16
PAYLOAD_BYTES = VERSION_BYTES + CREATED_BYTES + ID_BYTES
CURSOR_LENGTH = 52
CURSOR_PATTERN = f"^[A-Za-z0-9_-]{{{CURSOR_LENGTH}}}$"
CURSOR_SHAPE = re.compile(CURSOR_PATTERN)
BYTE_ORDER: Final = "big"


class InvalidCursorError(ValueError):
    pass


def cursor_tag(secret: bytes, payload: bytes) -> bytes:
    return hmac.new(secret, CURSOR_LABEL + payload, hashlib.sha256).digest()[:TAG_BYTES]


@dataclass(frozen=True, slots=True)
class ReviewCursors:
    secret: bytes
    previous_secret: bytes | None = None

    def encode(self, position: ReviewPosition) -> str:
        payload = (
            CURSOR_VERSION.to_bytes(VERSION_BYTES, BYTE_ORDER)
            + position.created_ms.to_bytes(CREATED_BYTES, BYTE_ORDER)
            + position.id.bytes
        )
        return base64.urlsafe_b64encode(payload + cursor_tag(self.secret, payload)).decode()

    def decode(self, cursor: str) -> ReviewPosition:
        if not CURSOR_SHAPE.fullmatch(cursor):
            message = "the cursor does not have the expected shape"
            raise InvalidCursorError(message)
        raw = base64.urlsafe_b64decode(cursor)
        payload, tag = raw[:PAYLOAD_BYTES], raw[PAYLOAD_BYTES:]
        if not self._signed(payload, tag):
            message = "the cursor signature does not match"
            raise InvalidCursorError(message)
        if payload[0] != CURSOR_VERSION:
            message = "the cursor version is unknown"
            raise InvalidCursorError(message)
        created = int.from_bytes(payload[VERSION_BYTES : VERSION_BYTES + CREATED_BYTES], BYTE_ORDER)
        return ReviewPosition(created, UUID(bytes=payload[VERSION_BYTES + CREATED_BYTES :]))

    def _signed(self, payload: bytes, tag: bytes) -> bool:
        keys = (self.secret,) if self.previous_secret is None else (self.secret, self.previous_secret)
        return any(compare_digest(cursor_tag(key, payload), tag) for key in keys)
