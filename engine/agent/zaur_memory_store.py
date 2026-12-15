"""Small, profile-local SQLite store for explicitly authorized ZAUR memories.

This module is deliberately not a Hermes MemoryProvider and is not registered by
Hermes. It has no model-facing tool or automatic transcript ingestion. Callers must
provide a server-side write-authorization callback for each mutation. Retrieval is
SQLite FTS5 lexical retrieval, not semantic/vector search.
"""

from __future__ import annotations

import json
import hashlib
import os
import re
import sqlite3
import time
import uuid
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Generator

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
_NORMALIZED_STOPWORDS = frozenset(
    "".join(
        character
        for character in unicodedata.normalize("NFKD", word.casefold())
        if not unicodedata.combining(character)
    )
    for word in _STOPWORDS
)
_TERM_SYNONYMS = {
    "estilo": "preferencia",
    "estilos": "preferencia",
    "formato": "preferencia",
    "formatos": "preferencia",
    "preference": "preferencia",
    "prefer": "preferencia",
    "prefers": "preferencia",
    "prefiere": "preferencia",
    "prefiero": "preferencia",
    "prefieren": "preferencia",
    "preferir": "preferencia",
    "preferencias": "preferencia",
    "preferia": "preferencia",
    # Natural choice questions often imply a preference without using the word
    # "preferir" (for example, "¿Qué asiento debería elegir?").
    "elegir": "preferencia",
    "elige": "preferencia",
    "elijo": "preferencia",
    "elegiria": "preferencia",
    "escoger": "preferencia",
    "escoge": "preferencia",
    "escojo": "preferencia",
    "escogeria": "preferencia",
    "recomendar": "preferencia",
    "recomiendas": "preferencia",
    "recomendaria": "preferencia",
    "recommend": "preferencia",
    "recommendation": "preferencia",
    "choose": "preferencia",
    "choosing": "preferencia",
    "informes": "informe",
    "report": "informe",
    "reports": "informe",
    "reporte": "informe",
    "reportes": "informe",
    "resultado": "informe",
    "resultados": "informe",
    "project": "proyecto",
    "projects": "proyecto",
    # Bounded Spanish and English surface forms for common personal-memory
    # questions. These are lexical aliases, not a semantic search model.
    "gusta": "preferencia",
    "gustaria": "preferencia",
    "asiento": "asiento",
    "asientos": "asiento",
    "plaza": "asiento",
    "plazas": "asiento",
    "sentarse": "asiento",
    "sentarme": "asiento",
    "sentado": "asiento",
    "sentada": "asiento",
    "seat": "asiento",
    "seats": "asiento",
    "viajar": "viaje",
    "viaja": "viaje",
    "viajo": "viaje",
    "viajan": "viaje",
    "viajando": "viaje",
    "viajes": "viaje",
    "travel": "viaje",
    "travels": "viaje",
    "trip": "viaje",
    "trips": "viaje",
    "ventanilla": "ventana",
    "window": "ventana",
    "windows": "ventana",
    "reunion": "reunion",
    "reuniones": "reunion",
    "revision": "reunion",
    "revisiones": "reunion",
    "meeting": "reunion",
    "meetings": "reunion",
    "persona": "contacto",
    "personas": "contacto",
    "contacto": "contacto",
    "contactar": "contacto",
    "contacte": "contacto",
    "escribir": "contacto",
    "escriba": "contacto",
    "seguimiento": "seguimiento",
    "followup": "seguimiento",
    "followups": "seguimiento",
    "dieta": "dieta",
    "dietas": "dieta",
    "alimentacion": "dieta",
    "alimentaria": "dieta",
    "alimentarias": "dieta",
    "vegetariano": "dieta",
    "vegetariana": "dieta",
    "vegetarian": "dieta",
    "carne": "dieta",
    "meat": "dieta",
    "evita": "dieta",
    "evitan": "dieta",
    "tarea": "pendiente",
    "tareas": "pendiente",
    "task": "pendiente",
    "tasks": "pendiente",
    "pendientes": "pendiente",
    "siguiente": "pendiente",
    "proxima": "pendiente",
    "proximo": "pendiente",
}
_FTS_TERM_VARIANTS: dict[str, tuple[str, ...]] = {}
for _surface, _canonical in _TERM_SYNONYMS.items():
    _FTS_TERM_VARIANTS.setdefault(_canonical, ())
    _FTS_TERM_VARIANTS[_canonical] = tuple(
        sorted(set(_FTS_TERM_VARIANTS[_canonical]) | {_surface})
    )
_MAX_CONTENT_CHARS = 8_000
_MAX_METADATA_CHARS = 4_096
_MAX_RESULTS = 20
_MAX_SCOPE_RECORDS = 500
_MAX_SCOPE_BYTES = 5 * 1024 * 1024
_MAX_APPROVAL_JOURNAL_ROWS = 2_048
_APPROVAL_ID_RE = re.compile(r"^[a-f0-9]{8}$")
_DIGEST_RE = re.compile(r"^[a-f0-9]{64}$")


def _normalized_memory_terms(text: str) -> list[str]:
    """Normalize accents and a small Spanish/English preference vocabulary for lexical recall."""
    terms: list[str] = []
    for raw in _TOKEN_RE.findall(text):
        term = "".join(
            character
            for character in unicodedata.normalize("NFKD", raw.casefold())
            if not unicodedata.combining(character)
        )
        term = _TERM_SYNONYMS.get(term, term)
        if term not in _NORMALIZED_STOPWORDS and term not in terms:
            terms.append(term)
    return terms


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
    def _connect(self) -> Generator[sqlite3.Connection, None, None]:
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
            db.execute(
                """CREATE TABLE IF NOT EXISTS approved_mutations (
                    approval_id TEXT NOT NULL,
                    operation_index INTEGER NOT NULL CHECK (operation_index = 0),
                    payload_digest TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    category TEXT NOT NULL,
                    action TEXT NOT NULL CHECK (action IN ('patch', 'remove')),
                    memory_id TEXT NOT NULL,
                    before_content TEXT,
                    after_content TEXT,
                    after_content_sha256 TEXT,
                    before_snapshot_sha256 TEXT NOT NULL,
                    after_snapshot_sha256 TEXT NOT NULL,
                    state TEXT NOT NULL CHECK (state IN ('prepared', 'applied')),
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (approval_id, operation_index)
                )"""
            )
            journal_columns = {
                str(column["name"])
                for column in db.execute("PRAGMA table_info(approved_mutations)")
            }
            if "after_content_sha256" not in journal_columns:
                db.execute(
                    "ALTER TABLE approved_mutations ADD COLUMN after_content_sha256 TEXT"
                )
                legacy = db.execute(
                    "SELECT approval_id, operation_index, after_content FROM approved_mutations WHERE action='patch' AND after_content IS NOT NULL"
                ).fetchall()
                for row in legacy:
                    db.execute(
                        "UPDATE approved_mutations SET after_content_sha256=? WHERE approval_id=? AND operation_index=?",
                        (
                            hashlib.sha256(
                                str(row["after_content"]).encode("utf-8")
                            ).hexdigest(),
                            row["approval_id"],
                            row["operation_index"],
                        ),
                    )
            # Older versions could mark a mutation applied while retaining the
            # before/after plaintext. Redact those rows on every open, after
            # preserving the only value needed for patch replay.
            legacy_applied = db.execute(
                "SELECT approval_id, operation_index, action, after_content, after_content_sha256 "
                "FROM approved_mutations WHERE state='applied'"
            ).fetchall()
            for row in legacy_applied:
                post_hash = row["after_content_sha256"]
                if (
                    row["action"] == "patch"
                    and row["after_content"] is not None
                    and not post_hash
                ):
                    post_hash = hashlib.sha256(
                        str(row["after_content"]).encode("utf-8")
                    ).hexdigest()
                db.execute(
                    "UPDATE approved_mutations SET after_content_sha256=?, before_content=NULL, after_content=NULL "
                    "WHERE approval_id=? AND operation_index=? AND state='applied'",
                    (post_hash, row["approval_id"], row["operation_index"]),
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

    def preflight_put_many(
        self,
        *,
        scope: str,
        category: str,
        items: Sequence[tuple[str, Mapping[str, Any]]],
    ) -> None:
        """Validate a whole authorized add batch without changing SQLite.

        Exact normalized duplicates are idempotent. A normalized-key collision
        whose stored text differs is rejected rather than overwriting a record.
        The final write repeats this check under its own SQLite transaction.
        """
        scope = self._validate_label(scope, "scope")
        category = self._validate_label(category, "category")
        self._authorize(scope, category, "write")
        prepared = self._prepare_put_many(items)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                self._preflight_put_many_db(db, scope, category, prepared)
            finally:
                db.rollback()

    def put_many(
        self,
        *,
        scope: str,
        category: str,
        provenance: str,
        items: Sequence[tuple[str, Mapping[str, Any]]],
    ) -> list[str]:
        """Atomically add an approved batch; duplicates are idempotent."""
        scope = self._validate_label(scope, "scope")
        category = self._validate_label(category, "category")
        provenance = self._validate_label(provenance, "provenance")
        self._authorize(scope, category, "write")
        prepared = self._prepare_put_many(items)
        now = time.time()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._preflight_put_many_db(db, scope, category, prepared)
            existing_rows = db.execute(
                "SELECT id, content, normalized_content FROM memories "
                "WHERE scope=? AND category=? AND status='active'",
                (scope, category),
            ).fetchall()
            existing = {str(row["normalized_content"]): row for row in existing_rows}
            ids: list[str] = []
            for content, normalized, metadata_json in prepared:
                row = existing.get(normalized)
                if row is not None:
                    ids.append(str(row["id"]))
                    continue
                record_id = str(uuid.uuid4())
                db.execute(
                    """INSERT INTO memories
                       (id, scope, category, content, normalized_content, created_at,
                        updated_at, provenance, metadata_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        record_id,
                        scope,
                        category,
                        content,
                        normalized,
                        now,
                        now,
                        provenance,
                        metadata_json,
                    ),
                )
                row = {
                    "id": record_id,
                    "content": content,
                    "normalized_content": normalized,
                }
                existing[normalized] = row
                ids.append(record_id)
        return ids

    def _prepare_put_many(
        self, items: Sequence[tuple[str, Mapping[str, Any]]]
    ) -> list[tuple[str, str, str]]:
        if (
            not isinstance(items, Sequence)
            or isinstance(items, (str, bytes))
            or not items
        ):
            raise ValueError("memory add batch must contain at least one item")
        prepared: list[tuple[str, str, str]] = []
        seen: dict[str, str] = {}
        for item in items:
            if not isinstance(item, tuple) or len(item) != 2:
                raise ValueError("memory add batch item is invalid")
            content, metadata = item
            if not isinstance(content, str) or not content.strip():
                raise ValueError("content must be a non-empty string")
            content = content.strip()
            if len(content) > _MAX_CONTENT_CHARS:
                raise ValueError("content exceeds the maximum size")
            normalized = self._normalize(content)
            metadata_json = self._serialize_metadata(metadata)
            old = seen.get(normalized)
            if old is not None:
                if old != content:
                    raise ValueError(
                        "memory add batch has a normalized-content collision"
                    )
                continue
            seen[normalized] = content
            prepared.append((content, normalized, metadata_json))
        return prepared

    def _preflight_put_many_db(
        self,
        db: sqlite3.Connection,
        scope: str,
        category: str,
        prepared: Sequence[tuple[str, str, str]],
    ) -> None:
        existing_rows = db.execute(
            "SELECT content, normalized_content FROM memories "
            "WHERE scope=? AND category=? AND status='active'",
            (scope, category),
        ).fetchall()
        existing = {
            str(row["normalized_content"]): str(row["content"]) for row in existing_rows
        }
        current = db.execute(
            "SELECT content, metadata_json FROM memories WHERE scope=? AND status='active'",
            (scope,),
        ).fetchall()
        records = len(current)
        used_bytes = sum(
            len(str(row["content"]).encode("utf-8"))
            + len(str(row["metadata_json"]).encode("utf-8"))
            for row in current
        )
        for content, normalized, metadata_json in prepared:
            prior = existing.get(normalized)
            if prior is not None:
                if prior != content:
                    raise ValueError(
                        "memory normalized-content collision with an existing record"
                    )
                continue
            records += 1
            used_bytes += len(content.encode("utf-8")) + len(
                metadata_json.encode("utf-8")
            )
            existing[normalized] = content
        if records > _MAX_SCOPE_RECORDS or used_bytes > _MAX_SCOPE_BYTES:
            raise ValueError("memory scope exceeds its storage limit")

    def get(self, *, scope: str, memory_id: str) -> MemoryRecord | None:
        scope = self._validate_label(scope, "scope")
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM memories WHERE id=? AND scope=? AND status='active'",
                (memory_id, scope),
            ).fetchone()
        return self._record(row) if row else None

    def list_active(
        self,
        *,
        scope: str,
        category: str,
        limit: int = 5,
        allowed_provenance: Sequence[str] | None = None,
    ) -> list[MemoryRecord]:
        """List a small, scoped set of active records for explicit owner queries."""
        scope = self._validate_label(scope, "scope")
        category = self._validate_label(category, "category")
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be a positive integer")
        safe_limit = min(limit, _MAX_RESULTS)
        provenance = tuple(allowed_provenance or ())
        if any(
            not isinstance(item, str) or not item or len(item) > 64
            for item in provenance
        ):
            raise ValueError("allowed provenance values are invalid")
        query = (
            "SELECT * FROM memories WHERE scope=? AND category=? AND status='active'"
        )
        params: list[Any] = [scope, category]
        if allowed_provenance is not None:
            if not provenance:
                return []
            query += f" AND provenance IN ({','.join('?' for _ in provenance)})"
            params.extend(provenance)
        query += " ORDER BY updated_at DESC, created_at DESC, id LIMIT ?"
        params.append(safe_limit)
        with self._connect() as db:
            rows = db.execute(query, params).fetchall()
        return [self._record(row) for row in rows]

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

    def prepare_approved_mutation(
        self,
        *,
        approval_id: str,
        payload_digest: str,
        scope: str,
        category: str,
        action: str,
        before_content: str,
        after_content: str | None,
        before_snapshot_sha256: str,
        after_snapshot_sha256: str,
    ) -> dict[str, Any]:
        """Persist one exact pre/post intent before the canonical Hermes write."""
        if not _APPROVAL_ID_RE.fullmatch(approval_id) or not _DIGEST_RE.fullmatch(
            payload_digest
        ):
            raise ValueError("approved memory identity or digest is invalid")
        scope, category = (
            self._validate_label(scope, "scope"),
            self._validate_label(category, "category"),
        )
        if action not in {"patch", "remove"}:
            raise ValueError("unsupported approved memory mutation")
        if (
            not isinstance(before_content, str)
            or not before_content
            or len(before_content) > _MAX_CONTENT_CHARS
        ):
            raise ValueError("approved memory preimage is invalid")
        if action == "patch" and (
            not isinstance(after_content, str)
            or not after_content
            or len(after_content) > _MAX_CONTENT_CHARS
        ):
            raise ValueError("approved memory postimage is invalid")
        if action == "remove" and after_content is not None:
            raise ValueError("remove mutation has an unexpected postimage")
        after_content_sha256 = (
            hashlib.sha256(after_content.encode("utf-8")).hexdigest()
            if isinstance(after_content, str)
            else None
        )
        if (
            not _DIGEST_RE.fullmatch(before_snapshot_sha256)
            or not _DIGEST_RE.fullmatch(after_snapshot_sha256)
            or before_snapshot_sha256 == after_snapshot_sha256
        ):
            raise ValueError("approved memory snapshot digest is invalid")
        self._authorize(scope, category, "delete" if action == "remove" else "write")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute(
                "SELECT * FROM approved_mutations WHERE approval_id=? AND operation_index=0",
                (approval_id,),
            ).fetchone()
            if old is not None:
                immutable_expected = (
                    payload_digest,
                    scope,
                    category,
                    action,
                    before_snapshot_sha256,
                    after_snapshot_sha256,
                    after_content_sha256,
                )
                immutable_actual = tuple(
                    old[key]
                    for key in (
                        "payload_digest",
                        "scope",
                        "category",
                        "action",
                        "before_snapshot_sha256",
                        "after_snapshot_sha256",
                        "after_content_sha256",
                    )
                )
                prepared_content_matches = old["state"] == "applied" or (
                    old["before_content"] == before_content
                    and old["after_content"] == after_content
                )
                if (
                    immutable_actual != immutable_expected
                    or not prepared_content_matches
                ):
                    raise ValueError("approved memory journal identity was reused")
                return dict(old)
            rows = db.execute(
                "SELECT id FROM memories WHERE scope=? AND category=? AND content=? AND status='active'",
                (scope, category, before_content),
            ).fetchall()
            if len(rows) != 1:
                raise ValueError(
                    "approved preimage does not identify one SQLite memory"
                )
            memory_id = str(rows[0]["id"])
            if action == "patch":
                normalized = self._normalize(str(after_content))
                conflict = db.execute(
                    "SELECT 1 FROM memories WHERE scope=? AND category=? AND normalized_content=? AND id<>? AND status='active' LIMIT 1",
                    (scope, category, normalized, memory_id),
                ).fetchone()
                if conflict is not None:
                    raise ValueError(
                        "approved patch conflicts with an existing SQLite memory"
                    )
                usage = db.execute(
                    "SELECT COUNT(*) AS records, COALESCE(SUM(length(content)+length(metadata_json)),0) AS bytes FROM memories WHERE scope=? AND id<>?",
                    (scope, memory_id),
                ).fetchone()
                projected_records = int(usage["records"]) + 1
                projected_bytes = int(usage["bytes"]) + len(
                    str(after_content).encode("utf-8")
                )
                metadata = db.execute(
                    "SELECT metadata_json FROM memories WHERE id=? AND scope=?",
                    (memory_id, scope),
                ).fetchone()
                if metadata is None:
                    raise ValueError("approved SQLite preimage changed")
                projected_bytes += len(str(metadata["metadata_json"]).encode("utf-8"))
                if (
                    projected_records > _MAX_SCOPE_RECORDS
                    or projected_bytes > _MAX_SCOPE_BYTES
                ):
                    raise ValueError("approved patch exceeds SQLite scope limits")
            # Keep completed rows for idempotent approval retries. Never prune them
            # automatically: the corresponding Hermes pending record may survive a
            # crash independently. The hard cap bounds storage and fails closed.
            count = db.execute("SELECT COUNT(*) FROM approved_mutations").fetchone()[0]
            if int(count) >= _MAX_APPROVAL_JOURNAL_ROWS:
                raise ValueError("approved memory journal reached its storage limit")
            now = time.time()
            db.execute(
                """INSERT INTO approved_mutations
                   (approval_id, operation_index, payload_digest, scope, category,
                    action, memory_id, before_content, after_content,
                    after_content_sha256, before_snapshot_sha256, after_snapshot_sha256,
                    state, created_at, updated_at)
                   VALUES (?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'prepared', ?, ?)""",
                (
                    approval_id,
                    payload_digest,
                    scope,
                    category,
                    action,
                    memory_id,
                    before_content,
                    after_content,
                    after_content_sha256,
                    before_snapshot_sha256,
                    after_snapshot_sha256,
                    now,
                    now,
                ),
            )
            return dict(
                db.execute(
                    "SELECT * FROM approved_mutations WHERE approval_id=? AND operation_index=0",
                    (approval_id,),
                ).fetchone()
            )

    def get_approved_mutation(self, *, approval_id: str, payload_digest: str):
        if not _APPROVAL_ID_RE.fullmatch(approval_id) or not _DIGEST_RE.fullmatch(
            payload_digest
        ):
            raise ValueError("approved memory identity or digest is invalid")
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM approved_mutations WHERE approval_id=? AND operation_index=0 AND payload_digest=?",
                (approval_id, payload_digest),
            ).fetchone()
        return dict(row) if row is not None else None

    def prune_completed_approval_journals(self, *, active_pending_ids: set[str]) -> int:
        """Delete applied rows only after the native pending queue proves they are orphaned."""
        if not isinstance(active_pending_ids, set) or any(
            not isinstance(item, str) or not _APPROVAL_ID_RE.fullmatch(item)
            for item in active_pending_ids
        ):
            raise ValueError("active pending approval IDs are invalid")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                "SELECT approval_id FROM approved_mutations WHERE state='applied'"
            ).fetchall()
            orphan_ids = sorted(
                str(row["approval_id"])
                for row in rows
                if str(row["approval_id"]) not in active_pending_ids
            )
            for approval_id in orphan_ids:
                db.execute(
                    "DELETE FROM approved_mutations WHERE approval_id=? AND state='applied'",
                    (approval_id,),
                )
        return len(orphan_ids)

    def discard_rejected_prepared_mutation(
        self,
        *,
        approval_id: str,
        payload_digest: str,
        scope: str,
        category: str,
        action: str,
        memory_id: str,
        before_content: str,
    ) -> bool:
        """Discard an orphan prepared intent only while its exact SQLite preimage remains."""
        if not _APPROVAL_ID_RE.fullmatch(approval_id) or not _DIGEST_RE.fullmatch(
            payload_digest
        ):
            raise ValueError("approved memory identity or digest is invalid")
        scope, category = (
            self._validate_label(scope, "scope"),
            self._validate_label(category, "category"),
        )
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            journal = db.execute(
                "SELECT * FROM approved_mutations WHERE approval_id=? AND operation_index=0 AND payload_digest=?",
                (approval_id, payload_digest),
            ).fetchone()
            if journal is None:
                return True
            expected = (scope, category, action, memory_id, before_content)
            actual = tuple(
                journal[key]
                for key in (
                    "scope",
                    "category",
                    "action",
                    "memory_id",
                    "before_content",
                )
            )
            if journal["state"] != "prepared" or actual != expected:
                return False
            preimage = db.execute(
                "SELECT 1 FROM memories WHERE id=? AND scope=? AND category=? AND content=? AND status='active'",
                (memory_id, scope, category, before_content),
            ).fetchone()
            if preimage is None:
                return False
            deleted = db.execute(
                "DELETE FROM approved_mutations WHERE approval_id=? AND operation_index=0 AND payload_digest=? AND state='prepared'",
                (approval_id, payload_digest),
            )
            return deleted.rowcount == 1

    def apply_approved_mutation(
        self, *, approval_id: str, payload_digest: str, canonical_snapshot_sha256: str
    ) -> bool:
        """Atomically mutate the mirror and mark the durable journal applied."""
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM approved_mutations WHERE approval_id=? AND operation_index=0 AND payload_digest=?",
                (approval_id, payload_digest),
            ).fetchone()
            if row is None or row["after_snapshot_sha256"] != canonical_snapshot_sha256:
                raise ValueError("approved memory journal/postimage mismatch")
            if row["state"] == "applied":
                if row["action"] == "remove":
                    current = db.execute(
                        "SELECT 1 FROM memories WHERE id=? AND scope=? AND category=?",
                        (row["memory_id"], row["scope"], row["category"]),
                    ).fetchone()
                    if current is not None:
                        raise ValueError(
                            "removed SQLite postimage no longer matches journal"
                        )
                else:
                    current = db.execute(
                        "SELECT content FROM memories WHERE id=? AND scope=? AND category=? AND status='active'",
                        (row["memory_id"], row["scope"], row["category"]),
                    ).fetchone()
                    if (
                        current is None
                        or row["after_content_sha256"] is None
                        or hashlib.sha256(
                            str(current["content"]).encode("utf-8")
                        ).hexdigest()
                        != row["after_content_sha256"]
                    ):
                        raise ValueError(
                            "patched SQLite postimage no longer matches journal"
                        )
                return True
            self._authorize(
                str(row["scope"]),
                str(row["category"]),
                "delete" if row["action"] == "remove" else "write",
            )
            if row["action"] == "remove":
                changed = db.execute(
                    "DELETE FROM memories WHERE id=? AND scope=? AND category=? AND content=? AND status='active'",
                    (
                        row["memory_id"],
                        row["scope"],
                        row["category"],
                        row["before_content"],
                    ),
                )
            else:
                content = str(row["after_content"])
                normalized = self._normalize(content)
                conflict = db.execute(
                    "SELECT 1 FROM memories WHERE scope=? AND category=? AND normalized_content=? AND id<>? AND status='active' LIMIT 1",
                    (row["scope"], row["category"], normalized, row["memory_id"]),
                ).fetchone()
                if conflict is not None:
                    raise ValueError(
                        "approved patch conflicts with an existing SQLite memory"
                    )
                usage = db.execute(
                    "SELECT COUNT(*) AS records, COALESCE(SUM(length(content)+length(metadata_json)),0) AS bytes FROM memories WHERE scope=? AND id<>?",
                    (row["scope"], row["memory_id"]),
                ).fetchone()
                metadata = db.execute(
                    "SELECT metadata_json FROM memories WHERE id=? AND scope=? AND content=? AND category=? AND status='active'",
                    (
                        row["memory_id"],
                        row["scope"],
                        row["before_content"],
                        row["category"],
                    ),
                ).fetchone()
                if metadata is None:
                    raise ValueError("SQLite memory preimage changed after approval")
                projected_records = int(usage["records"]) + 1
                projected_bytes = (
                    int(usage["bytes"])
                    + len(content.encode("utf-8"))
                    + len(str(metadata["metadata_json"]).encode("utf-8"))
                )
                if (
                    projected_records > _MAX_SCOPE_RECORDS
                    or projected_bytes > _MAX_SCOPE_BYTES
                ):
                    raise ValueError("approved patch exceeds SQLite scope limits")
                changed = db.execute(
                    "UPDATE memories SET content=?, normalized_content=?, updated_at=?, provenance='hermes-approved-patch' WHERE id=? AND scope=? AND category=? AND content=? AND status='active'",
                    (
                        content,
                        normalized,
                        time.time(),
                        row["memory_id"],
                        row["scope"],
                        row["category"],
                        row["before_content"],
                    ),
                )
            if changed.rowcount != 1:
                raise ValueError("SQLite memory preimage changed after approval")
            db.execute(
                "UPDATE approved_mutations SET state='applied', before_content=NULL, after_content=NULL, updated_at=? WHERE approval_id=? AND operation_index=0 AND payload_digest=?",
                (time.time(), approval_id, payload_digest),
            )
        return True

    def search(
        self,
        *,
        scope: str,
        query: str,
        limit: int = 5,
        allowed_provenance: Sequence[str] | None = None,
    ) -> list[MemoryRecord]:
        """Return scope-isolated lexical matches; FTS syntax is never caller-controlled."""
        scope = self._validate_label(scope, "scope")
        if not isinstance(query, str) or len(query) > 2_000:
            raise ValueError("query must be a string no longer than 2000 characters")
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be a positive integer")
        safe_limit = min(limit, _MAX_RESULTS)
        provenance = tuple(allowed_provenance or ())
        if any(
            not isinstance(item, str) or not item or len(item) > 64
            for item in provenance
        ):
            raise ValueError("allowed provenance values are invalid")
        terms = _normalized_memory_terms(query)[:32]
        if not terms:
            return []
        # Loose lexical matching tolerates natural questions that add words absent
        # from a stored sentence. Ranking remains FTS5 lexical; this is not semantic
        # or embedding retrieval.
        # FTS5 indexes the original text, while the overlap/ranking pass uses
        # normalized terms. Expand canonical words back to their known lexical
        # surfaces so e.g. "prefiero informes" is findable from "estilo ... informes"
        # even though FTS5 itself does not know those are preference synonyms.
        fts_terms = {
            variant
            for term in terms
            for variant in (term, *_FTS_TERM_VARIANTS.get(term, ()))
        }
        fts_query = " OR ".join(
            '"' + term.replace('"', '""') + '"' for term in sorted(fts_terms)
        )
        provenance_filter = ""
        params: list[Any] = [fts_query, scope]
        if allowed_provenance is not None:
            if not provenance:
                return []
            provenance_filter = (
                f" AND m.provenance IN ({','.join('?' for _ in provenance)})"
            )
            params.extend(provenance)
        params.append(_MAX_RESULTS)
        with self._connect() as db:
            rows = db.execute(
                f"""SELECT m.* FROM memories_fts f
                   JOIN memories m ON m.id=f.id
                   WHERE memories_fts MATCH ? AND m.scope=? AND m.status='active'
                   {provenance_filter}
                   ORDER BY bm25(memories_fts), m.updated_at DESC LIMIT ?""",
                params,
            ).fetchall()
        minimum_overlap = 1 if len(terms) == 1 else 2
        query_terms = set(terms)
        records: list[MemoryRecord] = []
        for row in rows:
            record = self._record(row)
            content_terms = set(_normalized_memory_terms(record.content))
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
