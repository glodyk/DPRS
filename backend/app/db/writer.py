"""The single database writer (ADR-05, condition 1 of the DuckDB evaluation).

DuckDB uses optimistic concurrency: two writers touching the same rows abort each other
("Conflict on update"). DPRS therefore has exactly ONE thread that writes. Anyone who
needs to write (API handlers, the job manager receiving results from parallel OCR worker
processes) submits a function; the writer runs it on its own cursor.

Small transactional tasks that arrive close together are committed as one group
(condition 2): DuckDB commits are expensive (~hundreds/second), so grouping keeps
throughput high. If a grouped transaction fails, each task is retried alone so one bad
task cannot discard the others.
"""

from __future__ import annotations

import contextlib
import functools
import logging
import queue
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future
from dataclasses import dataclass, field
from typing import Any, TypeVar

import duckdb

from app.db.connection import Database

logger = logging.getLogger(__name__)

T = TypeVar("T")
WriteFn = Callable[[duckdb.DuckDBPyConnection], Any]


@dataclass
class _Task:
    fn: WriteFn
    transactional: bool
    future: Future[Any] = field(default_factory=Future)


_STOP = object()


class WriterStoppedError(RuntimeError):
    pass


class WriteOutsideWriterError(RuntimeError):
    """A repository write function was called outside a ``DatabaseWriter`` task."""


# Set only while the writer thread runs a task (inside its transaction, or alone).
_task_scope = threading.local()


def in_writer_task() -> bool:
    """True while the current thread is executing a ``DatabaseWriter`` task."""
    return bool(getattr(_task_scope, "active", False))


@contextlib.contextmanager
def _writer_task() -> Iterator[None]:
    _task_scope.active = True
    try:
        yield
    finally:
        _task_scope.active = False


def writer_only[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    """Mark a repository function as a write path: it may only run inside a writer task.

    DuckDB has no triggers, so the write rules (DATABASE.md §2.5) are enforced in the
    repositories. This guard makes "writes only through DatabaseWriter" (ADR-05) a runtime
    check as well; ``tests/unit/test_write_rules.py`` checks that every function that
    writes an M3 table carries it.
    """

    @functools.wraps(fn)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        if not in_writer_task():
            raise WriteOutsideWriterError(
                f"{fn.__module__}.{fn.__qualname__} must run inside a DatabaseWriter task"
            )
        return fn(*args, **kwargs)

    wrapper.__dprs_writer_only__ = True  # type: ignore[attr-defined]
    return wrapper


class DatabaseWriter:
    def __init__(self, db: Database, *, max_batch: int = 200, max_delay_s: float = 0.05) -> None:
        self._db = db
        self._max_batch = max_batch
        self._max_delay_s = max_delay_s
        self._queue: queue.Queue[_Task | object] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._accepting = False
        self.committed_groups = 0  # observable for tests/health

    # Lifecycle -------------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def queue_size(self) -> int:
        return self._queue.qsize()

    def start(self) -> None:
        if self.running:
            return
        self._accepting = True
        self._thread = threading.Thread(target=self._run, name="dprs-db-writer", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 30.0) -> None:
        """Stop accepting work, finish everything already queued, then exit."""
        if not self.running:
            return
        self._accepting = False
        self._queue.put(_STOP)
        assert self._thread is not None
        self._thread.join(timeout)
        if self._thread.is_alive():
            logger.error("DB writer did not stop within %.0fs", timeout)

    # Submitting ------------------------------------------------------------------------
    def submit(
        self, fn: Callable[[duckdb.DuckDBPyConnection], T], *, transactional: bool = True
    ) -> Future[T]:
        """Queue ``fn(cursor)``. ``transactional=False`` runs alone, outside BEGIN/COMMIT
        (for statements like ATTACH/COPY FROM DATABASE/EXPORT DATABASE)."""
        if not self._accepting:
            raise WriterStoppedError("Database writer is not running")
        task = _Task(fn, transactional)
        self._queue.put(task)
        return task.future

    def write(
        self,
        fn: Callable[[duckdb.DuckDBPyConnection], T],
        *,
        transactional: bool = True,
        timeout: float | None = 60.0,
    ) -> T:
        return self.submit(fn, transactional=transactional).result(timeout)

    # Worker thread ---------------------------------------------------------------------
    def _run(self) -> None:
        cur = self._db.cursor()
        try:
            stop = False
            while not stop:
                item = self._queue.get()
                if item is _STOP:
                    break
                assert isinstance(item, _Task)
                if not item.transactional:
                    self._run_alone(cur, item)
                    continue
                group = [item]
                deadline = time.monotonic() + self._max_delay_s
                while len(group) < self._max_batch:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    try:
                        nxt = self._queue.get(timeout=remaining)
                    except queue.Empty:
                        break
                    if nxt is _STOP:
                        stop = True
                        break
                    assert isinstance(nxt, _Task)
                    if not nxt.transactional:
                        self._run_group(cur, group)
                        group = []
                        self._run_alone(cur, nxt)
                        break
                    group.append(nxt)
                if group:
                    self._run_group(cur, group)
            self._drain(cur)
        finally:
            cur.close()

    def _drain(self, cur: duckdb.DuckDBPyConnection) -> None:
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                return
            if isinstance(item, _Task):
                if item.transactional:
                    self._run_group(cur, [item])
                else:
                    self._run_alone(cur, item)

    def _run_alone(self, cur: duckdb.DuckDBPyConnection, task: _Task) -> None:
        if not task.future.set_running_or_notify_cancel():
            return
        try:
            with _writer_task():
                result = task.fn(cur)
            task.future.set_result(result)
        except BaseException as exc:
            task.future.set_exception(exc)

    def _run_group(self, cur: duckdb.DuckDBPyConnection, group: list[_Task]) -> None:
        group = [t for t in group if t.future.set_running_or_notify_cancel()]
        if not group:
            return
        results: list[Any] = []
        try:
            cur.execute("BEGIN TRANSACTION")
            with _writer_task():
                for task in group:
                    results.append(task.fn(cur))
            cur.execute("COMMIT")
        except BaseException as exc:
            with contextlib.suppress(duckdb.Error):
                cur.execute("ROLLBACK")
            if len(group) == 1:
                group[0].future.set_exception(exc)
                return
            logger.warning("Grouped write of %d tasks failed; retrying one by one", len(group))
            for task in group:
                self._retry_single(cur, task)
            return
        self.committed_groups += 1
        for task, result in zip(group, results, strict=True):
            task.future.set_result(result)

    def _retry_single(self, cur: duckdb.DuckDBPyConnection, task: _Task) -> None:
        try:
            cur.execute("BEGIN TRANSACTION")
            with _writer_task():
                result = task.fn(cur)
            cur.execute("COMMIT")
            self.committed_groups += 1
            task.future.set_result(result)
        except BaseException as exc:
            with contextlib.suppress(duckdb.Error):
                cur.execute("ROLLBACK")
            task.future.set_exception(exc)
