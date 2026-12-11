"""Writer-enforced invariants (DATABASE.md §2.7, §2.10, ADR-50) and the writer guard.

* One chain and one active assignment per (segment_id, submission_id), for proposed,
  confirmed and unassigned, including attempts in one batch, in two batches and by
  direct repository calls.
* One chain and one current location per (source_id, relative_path): two initial
  creations, disappear/reappear with the same and with different content, A -> B -> A.
* Repository write functions refuse to run outside a DatabaseWriter task; a failing task
  rolls back alone without discarding other tasks of its group.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest

from app.core.errors import DecisionInvalidError, StaleBasisError, SubmissionClosedError
from app.core.ids import new_id
from app.db.writer import DatabaseWriter, WriteOutsideWriterError
from app.repositories import assignments, audit, locations
from tests.integration.m3_fixtures import (
    World,
    add_claim,
    add_decision,
    add_document,
    add_segment,
    add_source,
    add_submission,
    migrated,
    seed_world,
)

NOW = datetime(2026, 12, 11, 8, 0, tzinfo=UTC)


def seen(
    writer: DatabaseWriter,
    w: World,
    document_id: str,
    path: str = "folder/a.pdf",
    source_id: str | None = None,
) -> tuple[str, locations.Location]:
    location_id = new_id()
    return writer.write(
        lambda c: locations.record_seen_at_path(
            c,
            new_location_id=location_id,
            document_id=document_id,
            source_id=source_id or w.source_id,
            relative_path=path,
            file_name=path.rsplit("/", 1)[-1],
            size_bytes=10,
            mtime_ns=1,
            hints=None,
            run_id=w.run_id,
            seen_at=NOW,
        )
    )


def located_segment(writer: DatabaseWriter, w: World, content: str = "c1") -> str:
    document_id = add_document(writer, content)
    seen(writer, w, document_id, path=f"{content}.pdf")
    return add_segment(writer, document_id, w.run_id)


def count(db_reader: duckdb.DuckDBPyConnection, sql: str, params: list[object]) -> int:
    row = db_reader.execute(sql, params).fetchone()
    assert row is not None
    return int(row[0])


# Writer guard ---------------------------------------------------------------------------
def test_repository_writes_refuse_to_run_outside_the_writer(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        cur = db.cursor()
        try:
            with pytest.raises(WriteOutsideWriterError):
                audit.insert_audit_event(
                    cur, event_id=new_id(), actor_type="system", actor_ref="t", action="a.b"
                )
            with pytest.raises(WriteOutsideWriterError):
                assignments.append_assignment(
                    cur,
                    assignment_id=new_id(),
                    segment_id=new_id(),
                    submission_id=w.submission_id,
                    status="unassigned",
                    run_id=w.run_id,
                )
            with pytest.raises(WriteOutsideWriterError):
                locations.mark_missing(cur, new_id())
            assert cur.execute("SELECT count(*) FROM audit_events").fetchone() == (0,)
        finally:
            cur.close()


def test_failing_task_rolls_back_alone_inside_a_group(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        segment = located_segment(writer, w)
        good = [
            writer.submit(
                lambda c: audit.insert_audit_event(
                    c, event_id=new_id(), actor_type="system", actor_ref="t", action="t.good"
                )
            )
            for _ in range(5)
        ]
        first = new_id()
        ok = writer.submit(
            lambda c: assignments.append_assignment(
                c,
                assignment_id=first,
                segment_id=segment,
                submission_id=w.submission_id,
                status="unassigned",
                run_id=w.run_id,
            )
        )
        # A second initial row for the same pair in the same group: rejected, rolled back.
        bad = writer.submit(
            lambda c: (
                audit.insert_audit_event(
                    c, event_id=new_id(), actor_type="system", actor_ref="t", action="t.bad"
                ),
                assignments.append_assignment(
                    c,
                    assignment_id=new_id(),
                    segment_id=segment,
                    submission_id=w.submission_id,
                    status="unassigned",
                    run_id=w.run_id,
                ),
            )
        )
        for f in good:
            f.result(10)
        ok.result(10)
        with pytest.raises(StaleBasisError):
            bad.result(10)
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM audit_events", []) == 5
            assert count(cur, "SELECT count(*) FROM audit_events WHERE action='t.bad'", []) == 0
            assert count(cur, "SELECT count(*) FROM segment_assignments", []) == 1
            assert assignments.invariant_violations(cur) == []


# Segment assignments (ADR-50) --------------------------------------------------------------
def append(writer: DatabaseWriter, **kw: object) -> assignments.Assignment:
    kw.setdefault("assignment_id", new_id())
    return writer.write(lambda c: assignments.append_assignment(c, **kw))  # type: ignore[arg-type]


@pytest.mark.parametrize("first_status", ["proposed", "confirmed", "unassigned"])
def test_second_initial_assignment_is_rejected(tmp_path: Path, first_status: str) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        segment = located_segment(writer, w)
        claim = add_claim(writer, w.submission_id)
        origin_kw: dict[str, object] = (
            {"run_id": w.run_id}
            if first_status != "confirmed"
            else {"decision_id": add_decision(writer, w, segment)}
        )
        first = append(
            writer,
            segment_id=segment,
            submission_id=w.submission_id,
            status=first_status,
            claim_id=None if first_status == "unassigned" else claim,
            **origin_kw,
        )
        # Every kind of second initial row is refused, with the current head reported.
        for status in ("proposed", "confirmed", "unassigned"):
            with pytest.raises(StaleBasisError) as err:
                append(
                    writer,
                    segment_id=segment,
                    submission_id=w.submission_id,
                    status=status,
                    claim_id=None if status == "unassigned" else claim,
                    run_id=w.run_id,
                )
            assert err.value.extra == {"current_assignment_id": first.assignment_id}
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM segment_assignments", []) == 1
            assert assignments.invariant_violations(cur) == []


def test_two_initial_rows_in_one_batch_and_in_two_batches(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        segment = located_segment(writer, w)

        def both(c: duckdb.DuckDBPyConnection) -> None:
            for _ in range(2):
                assignments.append_assignment(
                    c,
                    assignment_id=new_id(),
                    segment_id=segment,
                    submission_id=w.submission_id,
                    status="unassigned",
                    run_id=w.run_id,
                )

        with pytest.raises(StaleBasisError):  # one batch: the whole task rolls back
            writer.write(both)
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM segment_assignments", []) == 0
        append(
            writer,
            segment_id=segment,
            submission_id=w.submission_id,
            status="unassigned",
            run_id=w.run_id,
        )
        with pytest.raises(StaleBasisError):  # a later batch (e.g. a re-scan)
            append(
                writer,
                segment_id=segment,
                submission_id=w.submission_id,
                status="unassigned",
                run_id=w.run_id,
            )
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM segment_assignments", []) == 1


def test_replacement_chain_and_stale_basis(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        segment = located_segment(writer, w)
        claim = add_claim(writer, w.submission_id)
        a1 = append(
            writer,
            segment_id=segment,
            submission_id=w.submission_id,
            status="unassigned",
            run_id=w.run_id,
        )
        d1 = add_decision(writer, w, a1.assignment_id)
        a2 = append(
            writer,
            segment_id=segment,
            submission_id=w.submission_id,
            status="confirmed",
            claim_id=claim,
            decision_id=d1,
            replaces_assignment_id=a1.assignment_id,
        )
        d2 = add_decision(writer, w, a1.assignment_id)
        with pytest.raises(StaleBasisError) as err:  # a1 is no longer the head
            append(
                writer,
                segment_id=segment,
                submission_id=w.submission_id,
                status="unassigned",
                decision_id=d2,
                replaces_assignment_id=a1.assignment_id,
            )
        assert err.value.extra == {"current_assignment_id": a2.assignment_id}
        a3 = append(
            writer,
            segment_id=segment,
            submission_id=w.submission_id,
            status="unassigned",
            decision_id=d2,
            replaces_assignment_id=a2.assignment_id,
        )
        with db.reader() as cur:
            active = assignments.active_assignment(cur, segment, w.submission_id)
            assert active is not None and active.assignment_id == a3.assignment_id
            assert assignments.invariant_violations(cur) == []
            assert count(cur, "SELECT count(*) FROM segment_assignments", []) == 3


def test_scope_is_per_submission(tmp_path: Path) -> None:
    """ADR-50: one document in two submissions has two independent chains."""
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        document_id = add_document(writer, "shared")
        seen(writer, w, document_id, path="shared.pdf")
        other_sub = new_id()
        writer.write(lambda c: add_submission(c, other_sub, w.facility_id))
        other_source = add_source(writer, other_sub)
        seen(writer, w, document_id, path="shared.pdf", source_id=other_source)
        segment = add_segment(writer, document_id, w.run_id)
        claim_a = add_claim(writer, w.submission_id)
        claim_b = add_claim(writer, other_sub)
        a = append(
            writer,
            segment_id=segment,
            submission_id=w.submission_id,
            status="proposed",
            claim_id=claim_a,
            run_id=w.run_id,
        )
        b = append(
            writer,
            segment_id=segment,
            submission_id=other_sub,
            status="proposed",
            claim_id=claim_b,
            run_id=w.run_id,
        )
        d = add_decision(writer, w, a.assignment_id)
        with pytest.raises(DecisionInvalidError):  # replacing a row of another pair
            append(
                writer,
                segment_id=segment,
                submission_id=w.submission_id,
                status="unassigned",
                decision_id=d,
                replaces_assignment_id=b.assignment_id,
            )
        with pytest.raises(DecisionInvalidError):  # claim of the other submission
            append(
                writer,
                segment_id=segment,
                submission_id=w.submission_id,
                status="confirmed",
                claim_id=claim_b,
                decision_id=d,
                replaces_assignment_id=a.assignment_id,
            )
        with db.reader() as cur:
            assert assignments.invariant_violations(cur) == []
            assert count(cur, "SELECT count(*) FROM segment_assignments", []) == 2


def test_segment_must_belong_to_submission_and_closed_is_refused(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        segment = located_segment(writer, w)
        other_sub = new_id()
        writer.write(lambda c: add_submission(c, other_sub, w.facility_id))
        with pytest.raises(DecisionInvalidError):  # no location in other_sub's sources
            append(
                writer,
                segment_id=segment,
                submission_id=other_sub,
                status="unassigned",
                run_id=w.run_id,
            )
        closed = seed_world(writer, status="closed")
        closed_segment = located_segment_closed(writer, closed)
        with pytest.raises(SubmissionClosedError):
            append(
                writer,
                segment_id=closed_segment,
                submission_id=closed.submission_id,
                status="unassigned",
                run_id=closed.run_id,
            )
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM segment_assignments", []) == 0


def located_segment_closed(writer: DatabaseWriter, w: World) -> str:
    """Location inserted directly: the repository refuses closed submissions."""
    document_id = add_document(writer, "closed")
    writer.write(
        lambda c: c.execute(
            "INSERT INTO document_locations (location_id, document_id, source_id, relative_path, "
            "file_name, size_bytes, run_id) VALUES (?, ?, ?, 'x.pdf', 'x.pdf', 1, ?)",
            [new_id(), document_id, w.source_id, w.run_id],
        )
    )
    return add_segment(writer, document_id, w.run_id)


# Location chains ----------------------------------------------------------------------------
def test_two_initial_creations_for_one_path(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        doc = add_document(writer, "a")

        def twice(c: duckdb.DuckDBPyConnection) -> list[str]:
            out: list[str] = []
            for _ in range(2):
                outcome, _loc = locations.record_seen_at_path(
                    c,
                    new_location_id=new_id(),
                    document_id=doc,
                    source_id=w.source_id,
                    relative_path="p.pdf",
                    file_name="p.pdf",
                    size_bytes=1,
                    mtime_ns=1,
                    hints=None,
                    run_id=w.run_id,
                    seen_at=NOW,
                )
                out.append(outcome)
            return out

        assert writer.write(twice) == ["created", "seen"]  # one batch
        assert seen(writer, w, doc, "p.pdf")[0] == "seen"  # another batch / scan
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM document_locations", []) == 1
            assert locations.invariant_violations(cur) == []


def test_disappear_and_reappear_with_same_content_reactivates(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        doc = add_document(writer, "a")
        _, first = seen(writer, w, doc)
        writer.write(lambda c: locations.mark_missing(c, first.location_id))
        outcome, again = seen(writer, w, doc)
        assert outcome == "reactivated" and again.location_id == first.location_id
        with db.reader() as cur:
            row = cur.execute(
                "SELECT count(*), bool_and(is_present) FROM document_locations"
            ).fetchone()
            assert row == (1, True)
            assert locations.invariant_violations(cur) == []


def test_reappear_with_different_content_replaces_the_head(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        doc_a, doc_b = add_document(writer, "a"), add_document(writer, "b")
        _, first = seen(writer, w, doc_a)
        writer.write(lambda c: locations.mark_missing(c, first.location_id))
        outcome, second = seen(writer, w, doc_b)
        assert outcome == "replaced" and second.replaces_location_id == first.location_id
        # Content changed without disappearing first, back to A: a new row again.
        outcome, third = seen(writer, w, doc_a)
        assert outcome == "replaced" and third.replaces_location_id == second.location_id
        with db.reader() as cur:
            rows = cur.execute(
                "SELECT document_id, is_present FROM document_locations ORDER BY first_seen_at, "
                "location_id"
            ).fetchall()
            assert [(str(d), p) for d, p in rows] == [(doc_a, False), (doc_b, False), (doc_a, True)]
            head = locations.current_location(cur, w.source_id, "folder/a.pdf")
            assert head is not None and head.location_id == third.location_id
            assert locations.invariant_violations(cur) == []
            # Identity columns of earlier rows were never changed.
            row = cur.execute(
                "SELECT document_id, run_id, relative_path FROM document_locations "
                "WHERE location_id = ?",
                [first.location_id],
            ).fetchone()
            assert row is not None
            assert (str(row[0]), str(row[1]), row[2]) == (doc_a, w.run_id, "folder/a.pdf")


def test_location_writes_refused_for_closed_submission(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer, status="closed")
        doc = add_document(writer, "a")
        with pytest.raises(SubmissionClosedError):
            seen(writer, w, doc)
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM document_locations", []) == 0


# History links without a self-referencing FK (review PR #5, DATABASE.md §2.15 spike 4) -----
def test_assignment_replacing_an_unknown_or_foreign_row_is_rejected(tmp_path: Path) -> None:
    """``replaces_assignment_id`` has no FK: the repository is what refuses bad links."""
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        segment = located_segment(writer, w, "s1")
        other_segment = located_segment(writer, w, "s2")
        a = append(
            writer,
            segment_id=segment,
            submission_id=w.submission_id,
            status="unassigned",
            run_id=w.run_id,
        )
        b = append(
            writer,
            segment_id=other_segment,
            submission_id=w.submission_id,
            status="unassigned",
            run_id=w.run_id,
        )
        d = add_decision(writer, w, a.assignment_id)
        for bad in (new_id(), b.assignment_id):  # no such row; row of another segment
            with pytest.raises(DecisionInvalidError):
                append(
                    writer,
                    segment_id=segment,
                    submission_id=w.submission_id,
                    status="unassigned",
                    decision_id=d,
                    replaces_assignment_id=bad,
                )
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM segment_assignments", []) == 2
            assert assignments.broken_references(cur) == []
            assert assignments.invariant_violations(cur) == []


def test_location_chain_links_always_point_to_the_same_path(tmp_path: Path) -> None:
    """The replaced row is computed by the repository, never supplied by the caller."""
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        docs = [add_document(writer, x) for x in ("a", "b", "c")]
        for path in ("folder/a.pdf", "folder/b.pdf"):
            for doc in (*docs, docs[0]):
                seen(writer, w, doc, path=path)
        with pytest.raises(TypeError):  # no way to pass a replaced row
            writer.write(
                lambda c: locations.record_seen_at_path(  # type: ignore[call-arg]
                    c,
                    new_location_id=new_id(),
                    document_id=docs[0],
                    source_id=w.source_id,
                    relative_path="folder/c.pdf",
                    file_name="c.pdf",
                    size_bytes=10,
                    mtime_ns=1,
                    hints=None,
                    run_id=w.run_id,
                    seen_at=NOW,
                    replaces_location_id=new_id(),
                )
            )
        with pytest.raises(locations.LocationChainError):
            writer.write(lambda c: locations.mark_missing(c, new_id()))
        with db.reader() as cur:
            assert count(cur, "SELECT count(*) FROM document_locations", []) == 8
            assert locations.broken_references(cur) == []
            assert locations.invariant_violations(cur) == []


def test_broken_reference_checks_detect_rows_written_around_the_repository(
    tmp_path: Path,
) -> None:
    """What an FK would have refused is still detected: dangling and cross-chain links."""
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        doc = add_document(writer, "a")
        _, head_a = seen(writer, w, doc, path="a.pdf")
        segment = located_segment(writer, w, "s1")
        other_segment = located_segment(writer, w, "s2")
        a = append(
            writer,
            segment_id=other_segment,
            submission_id=w.submission_id,
            status="unassigned",
            run_id=w.run_id,
        )
        dangling_loc, cross_loc = new_id(), new_id()
        dangling_asg, cross_asg = new_id(), new_id()

        def raw(c: duckdb.DuckDBPyConnection) -> None:  # bypasses the repositories on purpose
            insert_loc = (
                "INSERT INTO document_locations (location_id, document_id, source_id, "
                "relative_path, file_name, size_bytes, run_id, replaces_location_id) "
                "VALUES (?, ?, ?, ?, 'x.pdf', 10, ?, ?)"
            )
            c.execute(insert_loc, [dangling_loc, doc, w.source_id, "x.pdf", w.run_id, new_id()])
            c.execute(
                insert_loc, [cross_loc, doc, w.source_id, "y.pdf", w.run_id, head_a.location_id]
            )
            insert_asg = (
                "INSERT INTO segment_assignments (assignment_id, segment_id, submission_id, "
                "status, run_id, replaces_assignment_id) VALUES (?, ?, ?, 'unassigned', ?, ?)"
            )
            c.execute(insert_asg, [dangling_asg, segment, w.submission_id, w.run_id, new_id()])
            c.execute(insert_asg, [cross_asg, segment, w.submission_id, w.run_id, a.assignment_id])

        writer.write(raw)
        with db.reader() as cur:
            assert sorted(locations.broken_references(cur)) == sorted(
                [(dangling_loc, "missing"), (cross_loc, "other_path")]
            )
            assert sorted(assignments.broken_references(cur)) == sorted(
                [(dangling_asg, "missing"), (cross_asg, "other_pair")]
            )
