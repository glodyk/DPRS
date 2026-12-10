import time
import uuid

from app.core.ids import is_uuid7, new_id, uuid7, uuid7_timestamp_ms


def test_format_version_and_variant() -> None:
    value = new_id()
    parsed = uuid.UUID(value)
    assert parsed.version == 7
    assert parsed.variant == uuid.RFC_4122
    assert value == str(parsed)  # canonical lowercase
    assert len(value) == 36


def test_timestamp_is_current() -> None:
    before = time.time_ns() // 1_000_000
    value = new_id()
    after = time.time_ns() // 1_000_000
    assert before <= uuid7_timestamp_ms(value) <= after + 1


def test_unique_and_monotonic_over_100k() -> None:
    ids = [new_id() for _ in range(100_000)]
    assert len(set(ids)) == len(ids)
    assert ids == sorted(ids)


def test_is_uuid7() -> None:
    assert is_uuid7(str(uuid7()))
    assert not is_uuid7(str(uuid.uuid4()))
    assert not is_uuid7(new_id().upper())
    assert not is_uuid7("not-a-uuid")
    assert not is_uuid7("")


def test_contains_no_business_data() -> None:
    # A document_id must not be derivable from (or contain) e.g. a SEP number.
    sep = "0001R0011025V000123"
    assert sep.lower() not in new_id()
