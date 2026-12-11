"""Static checks of the M3 write rules (DATABASE.md §2.5, M3_SPECIFICATION §6.2, AC-32).

DuckDB has no triggers, so append-only and "no delete" are enforced in the repositories.
This test scans every SQL string in ``app/`` and fails when:

* an M3 table is deleted from, truncated or dropped;
* an append-only table is updated (also via ``ON CONFLICT ... DO UPDATE`` / ``OR REPLACE``);
* an UPDATE sets a column that ``UPDATABLE`` does not allow (e.g. ``document_id`` of a
  location);
* INSERT/UPDATE SQL for an M3 table sits outside its owning repository module, or outside
  a function decorated with ``@writer_only``;
* a table name is formatted into INSERT/UPDATE/DELETE SQL (would bypass this scan);
* a repository write function is called outside a writer task (a ``tx_*`` function or a
  lambda handed to ``DatabaseWriter.write``/``submit``);
* an API error (``DPRSError``) is built from the text of a caught exception.

The negative tests at the end prove that each rule really fires (AC-32).
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass

from app.core import errors
from app.core.config import BACKEND_DIR
from app.repositories.m3_write_rules import APPEND_ONLY, M3_TABLES, OWNERS, UPDATABLE

APP_DIR = BACKEND_DIR / "app"
REPO_DIR = "app/repositories/"

_TABLE = r'"?([a-z_][a-z0-9_]*)"?'
_INSERT = re.compile(rf"\bINSERT\s+(?:OR\s+\w+\s+)?INTO\s+{_TABLE}", re.I)
_UPDATE = re.compile(
    rf"\bUPDATE\s+{_TABLE}\s+SET\s+(.*?)(?:\bWHERE\b|\bRETURNING\b|\bFROM\b|$)", re.I | re.S
)
_DELETE = re.compile(
    rf"\b(?:DELETE\s+FROM|TRUNCATE(?:\s+TABLE)?|DROP\s+TABLE(?:\s+IF\s+EXISTS)?)\s+{_TABLE}", re.I
)
_UPSERT = re.compile(r"\bON\s+CONFLICT\b.*\bDO\s+UPDATE\b|\bINSERT\s+OR\s+REPLACE\b", re.I | re.S)
_DYNAMIC = re.compile(r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+\{", re.I)


@dataclass(frozen=True)
class Violation:
    file: str
    line: int
    rule: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.rule}"


def _set_columns(clause: str) -> set[str]:
    cols = set()
    depth, start = 0, 0
    parts = []
    for i, ch in enumerate(clause):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(clause[start:i])
            start = i + 1
    parts.append(clause[start:])
    for part in parts:
        if "=" in part:
            cols.add(part.split("=", 1)[0].strip().strip('"').lower())
    return cols


def _literal_text(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else "{}"
            for v in node.values
        )
    return None


def _decorated_writer_only(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for dec in fn.decorator_list:
        name = dec.id if isinstance(dec, ast.Name) else getattr(dec, "attr", None)
        if name == "writer_only":
            return True
    return False


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    parents: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    return parents


def _enclosing(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> ast.AST | None:
    cur = parents.get(node)
    while cur is not None and not isinstance(
        cur, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda
    ):
        cur = parents.get(cur)
    return cur


def writer_only_functions(sources: dict[str, str]) -> set[str]:
    names = set()
    for rel, text in sources.items():
        if rel.startswith(REPO_DIR):
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.FunctionDef) and _decorated_writer_only(node):
                    names.add(node.name)
    return names


_DPRS_ERRORS = {
    name
    for name, obj in vars(errors).items()
    if isinstance(obj, type) and issubclass(obj, errors.DPRSError)
}


def scan(sources: dict[str, str]) -> list[Violation]:
    """``sources`` maps a path relative to backend/ (``app/...``) to its text."""
    write_fns = writer_only_functions(sources)
    found: list[Violation] = []
    for rel, text in sorted(sources.items()):
        tree = ast.parse(text)
        parents = _parents(tree)
        for node in ast.walk(tree):
            # SQL literals --------------------------------------------------------------
            sql = _literal_text(node)
            if sql is not None and not isinstance(parents.get(node), ast.JoinedStr):
                line = getattr(node, "lineno", 0)
                if _DYNAMIC.search(sql):
                    found.append(Violation(rel, line, "table name formatted into write SQL"))
                for match in _DELETE.finditer(sql):
                    if match.group(1).lower() in M3_TABLES:
                        found.append(Violation(rel, line, f"DELETE/TRUNCATE/DROP {match.group(1)}"))
                written: set[str] = set()
                for match in _INSERT.finditer(sql):
                    table = match.group(1).lower()
                    if table in M3_TABLES:
                        written.add(table)
                        if table in APPEND_ONLY and _UPSERT.search(sql):
                            found.append(Violation(rel, line, f"upsert into append-only {table}"))
                for match in _UPDATE.finditer(sql):
                    table = match.group(1).lower()
                    if table not in M3_TABLES:
                        continue
                    written.add(table)
                    if table in APPEND_ONLY:
                        found.append(Violation(rel, line, f"UPDATE of append-only {table}"))
                        continue
                    bad = _set_columns(match.group(2)) - UPDATABLE.get(table, frozenset())
                    if bad:
                        found.append(Violation(rel, line, f"UPDATE {table} sets {sorted(bad)}"))
                for table in written:
                    if OWNERS.get(table) != rel:
                        found.append(Violation(rel, line, f"write to {table} outside its owner"))
                    fn = _enclosing(node, parents)
                    if not (
                        isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef)
                        and _decorated_writer_only(fn)
                    ):
                        found.append(Violation(rel, line, f"write to {table} not @writer_only"))
            # Repository write calls ----------------------------------------------------
            if isinstance(node, ast.Call):
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
                if name in write_fns:
                    fn = _enclosing(node, parents)
                    ok = isinstance(fn, ast.Lambda) or (
                        isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef)
                        and (fn.name.startswith("tx_") or _decorated_writer_only(fn))
                    )
                    if not ok:
                        found.append(
                            Violation(rel, node.lineno, f"{name}() called outside a writer task")
                        )
            # DPRSError built from a caught exception -----------------------------------
            if isinstance(node, ast.ExceptHandler) and node.name:
                bound = node.name
                for inner in ast.walk(node):
                    if (
                        isinstance(inner, ast.Raise)
                        and isinstance(inner.exc, ast.Call)
                        and getattr(inner.exc.func, "id", None) in _DPRS_ERRORS
                    ):
                        inner_parents = _parents(inner.exc)
                        for leaf in ast.walk(inner.exc):
                            if isinstance(leaf, ast.Name) and leaf.id == bound:
                                up = inner_parents.get(leaf)
                                if not (
                                    isinstance(up, ast.Call)
                                    and getattr(up.func, "id", None) == "type"
                                ):
                                    found.append(
                                        Violation(
                                            rel, inner.lineno, "DPRSError built from exception text"
                                        )
                                    )
    return found


def app_sources() -> dict[str, str]:
    return {
        p.relative_to(BACKEND_DIR).as_posix(): p.read_text(encoding="utf-8")
        for p in sorted(APP_DIR.rglob("*.py"))
    }


def test_app_follows_the_write_rules() -> None:
    violations = scan(app_sources())
    assert violations == [], "\n".join(map(str, violations))


def test_owners_exist_and_declare_writer_only_functions() -> None:
    sources = app_sources()
    for owner in set(OWNERS.values()):
        assert owner in sources, owner
    fns = writer_only_functions(sources)
    assert {"append_assignment", "record_seen_at_path", "mark_missing"} <= fns
    assert {"insert_audit_event", "insert_key_version"} <= fns


def test_scan_sees_every_m3_table_write_in_app() -> None:
    """Sanity: the scanner finds the repository writes it is meant to police."""
    sources = app_sources()
    tables_written = set()
    for text in sources.values():
        for node in ast.walk(ast.parse(text)):
            sql = _literal_text(node)
            if sql:
                tables_written |= {m.group(1) for m in _INSERT.finditer(sql)} & M3_TABLES
    assert {"segment_assignments", "document_locations", "audit_events"} <= tables_written


# Negative tests: each rule fires (AC-32) -------------------------------------------------
def _owner_module(body: str, path: str = "app/repositories/assignments.py") -> dict[str, str]:
    return {path: "from app.db.writer import writer_only\n\n" + body}


def _rules(sources: dict[str, str]) -> list[str]:
    return [v.rule for v in scan(sources)]


def test_rejects_update_of_segment_assignments() -> None:
    src = _owner_module(
        "@writer_only\ndef f(c):\n"
        "    c.execute(\"UPDATE segment_assignments SET status = 'confirmed' WHERE x = 1\")\n"
    )
    assert "UPDATE of append-only segment_assignments" in _rules(src)


def test_rejects_update_of_location_document_id() -> None:
    src = _owner_module(
        "@writer_only\ndef f(c):\n"
        "    c.execute('UPDATE document_locations SET is_present = true, document_id = ? "
        "WHERE location_id = ?')\n",
        "app/repositories/locations.py",
    )
    assert "UPDATE document_locations sets ['document_id']" in _rules(src)


def test_rejects_delete_truncate_drop_of_m3_tables() -> None:
    src = _owner_module(
        "def f(c):\n"
        "    c.execute('DELETE FROM documents WHERE 1=1')\n"
        "    c.execute('TRUNCATE claim_submissions')\n"
        "    c.execute('DROP TABLE IF EXISTS audit_events')\n"
    )
    rules = _rules(src)
    assert "DELETE/TRUNCATE/DROP documents" in rules
    assert "DELETE/TRUNCATE/DROP claim_submissions" in rules
    assert "DELETE/TRUNCATE/DROP audit_events" in rules


def test_rejects_upsert_into_append_only() -> None:
    src = _owner_module(
        "@writer_only\ndef f(c):\n"
        "    c.execute('INSERT INTO segment_assignments VALUES (?) ON CONFLICT DO UPDATE SET "
        "status = 1')\n"
    )
    assert "upsert into append-only segment_assignments" in _rules(src)


def test_rejects_insert_outside_owner_and_outside_writer_only() -> None:
    src = {
        "app/services/elsewhere.py": (
            "def f(c):\n    c.execute('INSERT INTO audit_events VALUES (1)')\n"
        )
    }
    rules = _rules(src)
    assert "write to audit_events outside its owner" in rules
    assert "write to audit_events not @writer_only" in rules


def test_rejects_update_of_insert_only_table() -> None:
    src = _owner_module(
        "@writer_only\ndef f(c):\n    c.execute('UPDATE documents SET sha256 = ? WHERE 1=1')\n"
    )
    assert "UPDATE documents sets ['sha256']" in _rules(src)


def test_rejects_formatted_table_name() -> None:
    src = _owner_module("def f(c, t):\n    c.execute(f'DELETE FROM {t} WHERE 1=1')\n")
    assert "table name formatted into write SQL" in _rules(src)


def test_rejects_repository_write_called_outside_writer_task() -> None:
    src = {
        **_owner_module("@writer_only\ndef append_assignment(c):\n    pass\n"),
        "app/services/caller.py": (
            "from app.repositories import assignments\n"
            "def handler(cur):\n    assignments.append_assignment(cur)\n"
            "def tx_ok(cur):\n    assignments.append_assignment(cur)\n"
            "def submit(writer):\n    writer.write(lambda c: assignments.append_assignment(c))\n"
        ),
    }
    violations = [v for v in scan(src) if v.file == "app/services/caller.py"]
    assert [v.rule for v in violations] == ["append_assignment() called outside a writer task"]
    assert violations[0].line == 3


def test_rejects_dprs_error_built_from_exception_text() -> None:
    src = {
        "app/services/x.py": (
            "from app.core.errors import NotFoundError\n"
            "def f():\n"
            "    try:\n        pass\n"
            "    except OSError as exc:\n"
            "        raise NotFoundError(f'cannot open: {exc}') from exc\n"
            "def g():\n"
            "    try:\n        pass\n"
            "    except OSError as exc:\n"
            "        raise NotFoundError(type(exc).__name__) from exc\n"
        )
    }
    assert _rules(src) == ["DPRSError built from exception text"]
