"""Small, profile-local SQLite store for explicitly authorized ZAUR memories.

This module is deliberately not a Hermes MemoryProvider and is not registered by
Hermes. It has no model-facing tool or automatic transcript ingestion. Callers must
provide a server-side write-authorization callback for each mutation. Retrieval is
SQLite FTS5 lexical retrieval, not semantic/vector search.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")
_TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "the",
        "to",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
        "you",
        "your",
        "el",
        "la",
        "los",
        "las",
        "un",
        "una",
        "unos",
        "unas",
        "y",
        "de",
        "del",
        "en",
        "es",
        "por",
        "para",
        "que",
        "qué",
        "como",
        "cómo",
        "mi",
        "mis",
        "tu",
        "tus",
        "su",
        "sus",
        "quien",
        "quién",
        "cual",
        "cuál",
    }
)
_MAX_CONTENT_CHARS = 8_000
_MAX_METADATA_CHARS = 4_096
_MAX_RESULTS = 20
_MAX_SCOPE_RECORDS = 500
_MAX_SCOPE_BYTES = 5 * 1024 * 1024


class MemoryAuthorizationError(PermissionError):
    """The caller's deterministic policy did not authorize a memory mutation."""


@dataclass(frozen=True)
class MemoryRecord:
    id: str
    scope: str
    category: str
    content: str
    created_at: float
    updated_at: float
    provenance: str
    metadata: dict[str, Any]


def state_database_path(state_home: str | os.PathLike[str]) -> Path:
    """Create and return the SQLite path under ZAUR's configured state volume.

    Existing symlinked memory directories/database files are rejected instead of
    following them outside the state root. This is path hygiene, not an OS sandbox.
    """
    root = Path(state_home).expanduser().resolve(strict=True)
    memories = root / "memory"
    if memories.is_symlink():
        raise ValueError("ZAUR memory directory must not be a symlink")
    memories.mkdir(mode=0o700, exist_ok=True)
    if memories.is_symlink() or not memories.is_dir():
        raise ValueError("profile memories path is not a directory")
    os.chmod(memories, 0o700)
    database = memories / "structured.sqlite3"
    if database.is_symlink():
        raise ValueError("memory database must not be a symlink")
    if database.exists() and not database.is_file():
        raise ValueError("memory database path is not a regular file")
    return database


def existing_state_database_path(state_home: str | os.PathLike[str]) -> Path:
    """Resolve an existing memory DB without creating/chmodding anything.

    Intended for the runtime recall provider. Missing or unsafe paths are errors so
    read-only initialization cannot silently create an empty store.
    """
    root_input = Path(state_home).expanduser()
    if root_input.is_symlink():
        raise ValueError("ZAUR state home must not be a symlink")
    root = root_input.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("ZAUR state home is not a directory")
    memories = root / "memory"
    if memories.is_symlink() or not memories.is_dir():
        raise FileNotFoundError("ZAUR memory directory does not exist")
    database = memories / "structured.sqlite3"
    if database.is_symlink() or not database.is_file():
        raise FileNotFoundError("ZAUR memory database does not exist")
    if not os.access(database, os.R_OK):
        raise PermissionError("ZAUR memory database is not readable")
    return database


class ZaurMemoryStore:
    """State-volume structured memory with bounded FTS5 retrieval.

    The authorization callback is invoked immediately before every insert, update,
    or delete. A caller must bind it to a deterministic native approval/policy gate;
    passing an always-true callback would defeat that contract. ``scope`` is an
    opaque, server-resolved user/session key, never a value the model may choose.
    """

    def __init__(
        self,
        database: str | os.PathLike[str],
        *,
        authorize_write: Callable[[str, str, str], bool],
        _read_only: bool = False,
    ) -> None:
        if not callable(authorize_write):
            raise TypeError("authorize_write callback is required")
        self.database = Path(database)
        if self.database.is_symlink() or self.database.parent.is_symlink():
            raise ValueError("memory database path must not use a symlink")
        if self.database.exists() and not self.database.is_file():
            raise ValueError("memory database path is not a regular file")
        self._authorize_write = authorize_write
        self._read_only = _read_only
        if self._read_only:
            if not self.database.is_file() or not os.access(self.database, os.R_OK):
                raise FileNotFoundError("read-only ZAUR memory database is unavailable")
            self._validate_read_only_schema()
        else:
            self.database.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            self._initialize()

    @classmethod
    def for_state_home(
        cls,
        state_home: str | os.PathLike[str],
        *,
        authorize_write: Callable[[str, str, str], bool],
    ) -> ZaurMemoryStore:
        return cls(state_database_path(state_home), authorize_write=authorize_write)

    @classmethod
    def open_read_only_for_state_home(
        cls,
        state_home: str | os.PathLike[str],
    ) -> ZaurMemoryStore:
        """Open an existing profile store strictly read-only; never initialize it."""
        return cls(
            existing_state_database_path(state_home),
            authorize_write=lambda *_: False,
            _read_only=True,
        )

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self._read_only:
            # immutable=1 prevents SQLite from creating WAL/SHM sidecars while
            # opening a read-only runtime provider. ZAUR mutations use short-lived
            # connections and must be complete before a recall begins.
            connection = sqlite3.connect(
                f"{self.database.resolve(strict=True).as_uri()}?mode=ro&immutable=1",
                timeout=2.0,
                uri=True,
            )
        else:
            connection = sqlite3.connect(self.database, timeout=2.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=2000")
        connection.execute("PRAGMA foreign_keys=ON")
        if self._read_only:
            connection.execute("PRAGMA query_only=ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _validate_read_only_schema(self) -> None:
        """Fail closed if the existing database is not a ZAUR memory store."""
        with self._connect() as db:
            db.execute("SELECT id, scope, category, content FROM memories LIMIT 0")
            db.execute("SELECT id FROM memories_fts LIMIT 0")

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                """CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    scope TEXT NOT NULL,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    normalized_content TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    provenance TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active')),
                    UNIQUE(scope, category, normalized_content)
                )"""
            )
            db.execute(
                """CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                    id UNINDEXED, scope UNINDEXED, category UNINDEXED, content,
                    tokenize='unicode61'
                )"""
            )
            db.executescript(
                """
                CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                    INSERT INTO memories_fts(id, scope, category, content)
                    VALUES (new.id, new.scope, new.category, new.content);
                END;
                CREATE TRIGGER IF NOT EXISTS memories_ad AFTER DELETE ON memories BEGIN
                    DELETE FROM memories_fts WHERE id = old.id;
                END;
                CREATE TRIGGER IF NOT EXISTS memories_au AFTER UPDATE ON memories BEGIN
                    DELETE FROM memories_fts WHERE id = old.id;
                    INSERT INTO memories_fts(id, scope, category, content)
                    VALUES (new.id, new.scope, new.category, new.content);
                END;
                """
            )
        os.chmod(self.database, 0o600)

    @staticmethod
    def _validate_label(value: str, field: str) -> str:
        if not isinstance(value, str) or not _LABEL_RE.fullmatch(value):
            raise ValueError(f"{field} must be a 1-64 character safe label")
        return value

    @staticmethod
    def _normalize(content: str) -> str:
        return " ".join(content.casefold().split())

    @staticmethod
    def _serialize_metadata(metadata: Mapping[str, Any] | None) -> str:
        if metadata is None:
            metadata = {}
        if not isinstance(metadata, Mapping):
            raise ValueError("metadata must be an object")
        serialized = json.dumps(dict(metadata), ensure_ascii=False, sort_keys=True)
        if len(serialized) > _MAX_METADATA_CHARS:
            raise ValueError("metadata exceeds the maximum size")
        return serialized

    def _authorize(self, scope: str, category: str, action: str) -> None:
        if self._read_only:
            raise MemoryAuthorizationError("read-only memory store cannot be mutated")
        try:
            allowed = self._authorize_write(scope, category, action)
        except Exception as exc:
            raise MemoryAuthorizationError("memory write authorization failed") from exc
        if allowed is not True:
            raise MemoryAuthorizationError("memory write was not authorized")

    def put(
        self,
        *,
        scope: str,
        category: str,
        content: str,
        provenance: str,
        metadata: Mapping[str, Any] | None = None,
        memory_id: str | None = None,
    ) -> str:
        """Create or update a deduplicated record; return its stable ID."""
        scope = self._validate_label(scope, "scope")
        category = self._validate_label(category, "category")
        provenance = self._validate_label(provenance, "provenance")
        if not isinstance(content, str) or not content.strip():
            raise ValueError("content must be a non-empty string")
        content = content.strip()
        if len(content) > _MAX_CONTENT_CHARS:
            raise ValueError("content exceeds the maximum size")
        metadata_json = self._serialize_metadata(metadata)
        normalized = self._normalize(content)
        now = time.time()
        self._authorize(scope, category, "write")
        with self._connect() as db:
            existing = None
            if memory_id is not None:
                existing = db.execute(
                    "SELECT id, created_at FROM memories WHERE id=? AND scope=?",
                    (memory_id, scope),
                ).fetchone()
                if existing is None:
                    raise KeyError("memory not found in authorized scope")
            else:
                existing = db.execute(
                    "SELECT id, created_at FROM memories WHERE scope=? AND category=? AND normalized_content=?",
                    (scope, category, normalized),
                ).fetchone()
            record_id = str(existing["id"]) if existing else str(uuid.uuid4())
            created_at = float(existing["created_at"]) if existing else now
            current = db.execute(
                """SELECT COUNT(*) AS records,
                          COALESCE(SUM(length(content) + length(metadata_json)), 0) AS bytes
                   FROM memories WHERE scope=? AND id<>?""",
                (scope, record_id),
            ).fetchone()
            projected_records = int(current["records"]) + 1
            projected_bytes = (
                int(current["bytes"])
                + len(content.encode("utf-8"))
                + len(metadata_json.encode("utf-8"))
            )
            if (
                projected_records > _MAX_SCOPE_RECORDS
                or projected_bytes > _MAX_SCOPE_BYTES
            ):
                raise ValueError("memory scope exceeds its storage limit")
            db.execute(
                """INSERT INTO memories
                   (id, scope, category, content, normalized_content, created_at,
                    updated_at, provenance, metadata_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                     category=excluded.category, content=excluded.content,
                     normalized_content=excluded.normalized_content,
                     updated_at=excluded.updated_at, provenance=excluded.provenance,
                     metadata_json=excluded.metadata_json""",
                (
                    record_id,
                    scope,
                    category,
                    content,
                    normalized,
                    created_at,
                    now,
                    provenance,
                    metadata_json,
                ),
            )
        return record_id

    def get(self, *, scope: str, memory_id: str) -> MemoryRecord | None:
        scope = self._validate_label(scope, "scope")
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM memories WHERE id=? AND scope=? AND status='active'",
                (memory_id, scope),
            ).fetchone()
        return self._record(row) if row else None

    def delete(self, *, scope: str, memory_id: str) -> bool:
        scope = self._validate_label(scope, "scope")
        with self._connect() as db:
            # Acquire the write reservation before reading the category. A concurrent
            # updater must not change the authorization target between SELECT and DELETE.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT category FROM memories WHERE id=? AND scope=? AND status='active'",
                (memory_id, scope),
            ).fetchone()
            if row is None:
                return False
            # Authorize against the record category while holding the same write
            # transaction, so an update cannot change the approved target between
            # policy evaluation and deletion.
            self._authorize(scope, str(row["category"]), "delete")
            cursor = db.execute(
                "DELETE FROM memories WHERE id=? AND scope=?", (memory_id, scope)
            )
        return cursor.rowcount == 1

    def search(self, *, scope: str, query: str, limit: int = 5) -> list[MemoryRecord]:
        """Return scope-isolated lexical matches; FTS syntax is never caller-controlled."""
        scope = self._validate_label(scope, "scope")
        if not isinstance(query, str) or len(query) > 2_000:
            raise ValueError("query must be a string no longer than 2000 characters")
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be a positive integer")
        safe_limit = min(limit, _MAX_RESULTS)
        terms = [
            term
            for term in _TOKEN_RE.findall(query)
            if term.casefold() not in _STOPWORDS
        ][:32]
        if not terms:
            return []
        # Loose lexical matching tolerates natural questions that add words absent
        # from a stored sentence. Ranking remains FTS5 lexical; this is not semantic
        # or embedding retrieval.
        fts_query = " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)
        with self._connect() as db:
            rows = db.execute(
                """SELECT m.* FROM memories_fts f
                   JOIN memories m ON m.id=f.id
                   WHERE memories_fts MATCH ? AND m.scope=? AND m.status='active'
                   ORDER BY bm25(memories_fts), m.updated_at DESC LIMIT ?""",
                (fts_query, scope, _MAX_RESULTS),
            ).fetchall()
        minimum_overlap = 1 if len(terms) == 1 else 2
        query_terms = set(terms)
        records: list[MemoryRecord] = []
        for row in rows:
            record = self._record(row)
            content_terms = {
                term.casefold() for term in _TOKEN_RE.findall(record.content)
            }
            if len(query_terms & content_terms) >= minimum_overlap:
                records.append(record)
            if len(records) >= safe_limit:
                break
        return records

    @staticmethod
    def _record(row: sqlite3.Row) -> MemoryRecord:
        return MemoryRecord(
            id=str(row["id"]),
            scope=str(row["scope"]),
            category=str(row["category"]),
            content=str(row["content"]),
            created_at=float(row["created_at"]),
            updated_at=float(row["updated_at"]),
            provenance=str(row["provenance"]),
            metadata=json.loads(row["metadata_json"]),
        )
