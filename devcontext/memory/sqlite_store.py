from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from devcontext.core.models import (
    Decision,
    DecisionCreate,
    Document,
    Entity,
    FileScan,
    MemoryEvent,
    Project,
    ProjectCreate,
    Relationship,
    new_id,
    normalize_path,
    utc_now,
)
from devcontext.memory.ids import stable_id


class SQLiteStore:
    def __init__(self, db_path: Path | str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            yield conn
            conn.commit()
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                  id TEXT PRIMARY KEY,
                  name TEXT NOT NULL,
                  root_path TEXT NOT NULL,
                  created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS entities (
                  id TEXT PRIMARY KEY,
                  project_id TEXT NOT NULL,
                  type TEXT NOT NULL,
                  name TEXT NOT NULL,
                  file_path TEXT,
                  start_line INTEGER,
                  end_line INTEGER,
                  summary TEXT NOT NULL DEFAULT '',
                  metadata_json TEXT NOT NULL DEFAULT '{}',
                  updated_at TEXT NOT NULL,
                  FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_entities_project ON entities(project_id);
                CREATE INDEX IF NOT EXISTS idx_entities_file ON entities(project_id, file_path);
                CREATE INDEX IF NOT EXISTS idx_entities_name ON entities(project_id, name);

                CREATE TABLE IF NOT EXISTS relationships (
                  id TEXT PRIMARY KEY,
                  project_id TEXT NOT NULL,
                  source_entity_id TEXT NOT NULL,
                  relation_type TEXT NOT NULL,
                  target_entity_id TEXT NOT NULL,
                  confidence REAL NOT NULL DEFAULT 1.0,
                  metadata_json TEXT NOT NULL DEFAULT '{}',
                  FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_relationships_project ON relationships(project_id);
                CREATE INDEX IF NOT EXISTS idx_relationships_source ON relationships(project_id, source_entity_id);
                CREATE INDEX IF NOT EXISTS idx_relationships_target ON relationships(project_id, target_entity_id);

                CREATE TABLE IF NOT EXISTS decisions (
                  id TEXT PRIMARY KEY,
                  project_id TEXT NOT NULL,
                  title TEXT NOT NULL,
                  reason TEXT NOT NULL,
                  alternatives_json TEXT NOT NULL DEFAULT '[]',
                  related_entities_json TEXT NOT NULL DEFAULT '[]',
                  status TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_decisions_project ON decisions(project_id);

                CREATE TABLE IF NOT EXISTS memory_events (
                  id TEXT PRIMARY KEY,
                  project_id TEXT NOT NULL,
                  event_type TEXT NOT NULL,
                  description TEXT NOT NULL,
                  metadata_json TEXT NOT NULL DEFAULT '{}',
                  created_at TEXT NOT NULL,
                  FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_events_project ON memory_events(project_id);

                CREATE TABLE IF NOT EXISTS documents (
                  id TEXT PRIMARY KEY,
                  project_id TEXT NOT NULL,
                  kind TEXT NOT NULL,
                  ref_id TEXT NOT NULL,
                  title TEXT NOT NULL,
                  body TEXT NOT NULL,
                  file_path TEXT,
                  metadata_json TEXT NOT NULL DEFAULT '{}',
                  updated_at TEXT NOT NULL,
                  FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_documents_project ON documents(project_id);
                CREATE INDEX IF NOT EXISTS idx_documents_ref ON documents(project_id, ref_id);

                CREATE TABLE IF NOT EXISTS file_scans (
                  project_id TEXT NOT NULL,
                  file_path TEXT NOT NULL,
                  content_hash TEXT NOT NULL,
                  scanned_at TEXT NOT NULL,
                  PRIMARY KEY(project_id, file_path),
                  FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
                );
                """
            )

    def create_project(self, payload: ProjectCreate) -> Project:
        project = Project(
            id=new_id("proj"),
            name=payload.name.strip(),
            root_path=normalize_path(payload.root_path),
            created_at=utc_now(),
        )
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO projects (id, name, root_path, created_at) VALUES (?, ?, ?, ?)",
                (project.id, project.name, project.root_path, project.created_at),
            )
        return project

    def list_projects(self) -> list[Project]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
        return [self._project_from_row(row) for row in rows]

    def get_project(self, project_id: str) -> Project | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return self._project_from_row(row) if row else None

    def upsert_entities(self, entities: Iterable[Entity]) -> int:
        count = 0
        with self.connect() as conn:
            for entity in entities:
                conn.execute(
                    """
                    INSERT INTO entities
                      (id, project_id, type, name, file_path, start_line, end_line, summary, metadata_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                      type = excluded.type,
                      name = excluded.name,
                      file_path = excluded.file_path,
                      start_line = excluded.start_line,
                      end_line = excluded.end_line,
                      summary = excluded.summary,
                      metadata_json = excluded.metadata_json,
                      updated_at = excluded.updated_at
                    """,
                    (
                        entity.id,
                        entity.project_id,
                        entity.type.value,
                        entity.name,
                        entity.file_path,
                        entity.start_line,
                        entity.end_line,
                        entity.summary,
                        json.dumps(entity.metadata, sort_keys=True),
                        entity.updated_at,
                    ),
                )
                count += 1
        return count

    def upsert_relationships(self, relationships: Iterable[Relationship]) -> int:
        count = 0
        with self.connect() as conn:
            for relationship in relationships:
                conn.execute(
                    """
                    INSERT INTO relationships
                      (id, project_id, source_entity_id, relation_type, target_entity_id, confidence, metadata_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                      relation_type = excluded.relation_type,
                      confidence = excluded.confidence,
                      metadata_json = excluded.metadata_json
                    """,
                    (
                        relationship.id,
                        relationship.project_id,
                        relationship.source_entity_id,
                        relationship.relation_type.value,
                        relationship.target_entity_id,
                        relationship.confidence,
                        json.dumps(relationship.metadata, sort_keys=True),
                    ),
                )
                count += 1
        return count

    def upsert_documents(self, documents: Iterable[Document]) -> int:
        count = 0
        with self.connect() as conn:
            for document in documents:
                conn.execute(
                    """
                    INSERT INTO documents
                      (id, project_id, kind, ref_id, title, body, file_path, metadata_json, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                      kind = excluded.kind,
                      ref_id = excluded.ref_id,
                      title = excluded.title,
                      body = excluded.body,
                      file_path = excluded.file_path,
                      metadata_json = excluded.metadata_json,
                      updated_at = excluded.updated_at
                    """,
                    (
                        document.id,
                        document.project_id,
                        document.kind,
                        document.ref_id,
                        document.title,
                        document.body,
                        document.file_path,
                        json.dumps(document.metadata, sort_keys=True),
                        document.updated_at,
                    ),
                )
                count += 1
        return count

    def add_decision(self, project_id: str, payload: DecisionCreate) -> Decision:
        now = utc_now()
        decision = Decision(
            id=new_id("dec"),
            project_id=project_id,
            title=payload.title.strip(),
            reason=payload.reason.strip(),
            alternatives=payload.alternatives,
            related_entities=payload.related_entities,
            status=payload.status,
            created_at=now,
            updated_at=now,
        )
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO decisions
                  (id, project_id, title, reason, alternatives_json, related_entities_json, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    decision.id,
                    decision.project_id,
                    decision.title,
                    decision.reason,
                    json.dumps(decision.alternatives),
                    json.dumps(decision.related_entities),
                    decision.status.value,
                    decision.created_at,
                    decision.updated_at,
                ),
            )
        self.upsert_documents(
            [
                Document(
                    id=stable_id("doc", project_id, "decision", decision.id),
                    project_id=project_id,
                    kind="decision",
                    ref_id=decision.id,
                    title=decision.title,
                    body=f"Decision {decision.title}. Reason: {decision.reason}. Alternatives: {', '.join(decision.alternatives)}.",
                    metadata={"status": decision.status.value, "related_entities": decision.related_entities},
                    updated_at=decision.updated_at,
                )
            ]
        )
        return decision

    def add_event(
        self,
        project_id: str,
        event_type: str,
        description: str,
        metadata: dict[str, Any] | None = None,
    ) -> MemoryEvent:
        event = MemoryEvent(
            id=new_id("evt"),
            project_id=project_id,
            event_type=event_type,
            description=description,
            metadata=metadata or {},
            created_at=utc_now(),
        )
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO memory_events (id, project_id, event_type, description, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event.id,
                    event.project_id,
                    event.event_type,
                    event.description,
                    json.dumps(event.metadata, sort_keys=True),
                    event.created_at,
                ),
            )
        return event

    def record_file_scan(self, scan: FileScan) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO file_scans (project_id, file_path, content_hash, scanned_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(project_id, file_path) DO UPDATE SET
                  content_hash = excluded.content_hash,
                  scanned_at = excluded.scanned_at
                """,
                (scan.project_id, scan.file_path, scan.content_hash, scan.scanned_at),
            )

    def get_file_scan(self, project_id: str, file_path: str) -> FileScan | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM file_scans WHERE project_id = ? AND file_path = ?",
                (project_id, file_path),
            ).fetchone()
        return self._file_scan_from_row(row) if row else None

    def get_entities(self, project_id: str, limit: int = 500) -> list[Entity]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM entities WHERE project_id = ? ORDER BY type, name LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [self._entity_from_row(row) for row in rows]

    def get_entities_by_file(self, project_id: str, file_path: str) -> list[Entity]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM entities WHERE project_id = ? AND file_path = ? ORDER BY type, name",
                (project_id, file_path),
            ).fetchall()
        return [self._entity_from_row(row) for row in rows]

    def get_entities_by_ids(self, ids: Iterable[str]) -> list[Entity]:
        ids_list = list(dict.fromkeys(ids))
        if not ids_list:
            return []
        placeholders = ",".join("?" for _ in ids_list)
        with self.connect() as conn:
            rows = conn.execute(f"SELECT * FROM entities WHERE id IN ({placeholders})", ids_list).fetchall()
        by_id = {row["id"]: self._entity_from_row(row) for row in rows}
        return [by_id[item] for item in ids_list if item in by_id]

    def get_entity_by_name(self, project_id: str, name: str) -> Entity | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM entities WHERE project_id = ? AND lower(name) = lower(?) LIMIT 1",
                (project_id, name),
            ).fetchone()
        return self._entity_from_row(row) if row else None

    def get_relationships(self, project_id: str, limit: int = 500) -> list[Relationship]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM relationships WHERE project_id = ? LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [self._relationship_from_row(row) for row in rows]

    def get_relationships_for_entities(self, project_id: str, entity_ids: Iterable[str]) -> list[Relationship]:
        ids = list(dict.fromkeys(entity_ids))
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        params = [project_id, *ids, *ids]
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM relationships
                WHERE project_id = ?
                  AND (source_entity_id IN ({placeholders}) OR target_entity_id IN ({placeholders}))
                LIMIT 100
                """,
                params,
            ).fetchall()
        return [self._relationship_from_row(row) for row in rows]

    def get_decisions(self, project_id: str, limit: int = 200) -> list[Decision]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM decisions WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [self._decision_from_row(row) for row in rows]

    def get_events(self, project_id: str, limit: int = 100) -> list[MemoryEvent]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM memory_events WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [self._event_from_row(row) for row in rows]

    def get_documents(self, project_id: str, limit: int = 2_000) -> list[Document]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM documents WHERE project_id = ? ORDER BY updated_at DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [self._document_from_row(row) for row in rows]

    def delete_file_memory(self, project_id: str, file_path: str) -> None:
        old_entities = self.get_entities_by_file(project_id, file_path)
        old_ids = [entity.id for entity in old_entities]
        with self.connect() as conn:
            if old_ids:
                placeholders = ",".join("?" for _ in old_ids)
                conn.execute(
                    f"""
                    DELETE FROM relationships
                    WHERE project_id = ?
                      AND (source_entity_id IN ({placeholders}) OR target_entity_id IN ({placeholders}))
                    """,
                    [project_id, *old_ids, *old_ids],
                )
            conn.execute(
                "DELETE FROM documents WHERE project_id = ? AND file_path = ?",
                (project_id, file_path),
            )
            conn.execute(
                "DELETE FROM entities WHERE project_id = ? AND file_path = ?",
                (project_id, file_path),
            )

    def _project_from_row(self, row: sqlite3.Row) -> Project:
        return Project(id=row["id"], name=row["name"], root_path=row["root_path"], created_at=row["created_at"])

    def _entity_from_row(self, row: sqlite3.Row) -> Entity:
        return Entity(
            id=row["id"],
            project_id=row["project_id"],
            type=row["type"],
            name=row["name"],
            file_path=row["file_path"],
            start_line=row["start_line"],
            end_line=row["end_line"],
            summary=row["summary"],
            metadata=json.loads(row["metadata_json"] or "{}"),
            updated_at=row["updated_at"],
        )

    def _relationship_from_row(self, row: sqlite3.Row) -> Relationship:
        return Relationship(
            id=row["id"],
            project_id=row["project_id"],
            source_entity_id=row["source_entity_id"],
            relation_type=row["relation_type"],
            target_entity_id=row["target_entity_id"],
            confidence=row["confidence"],
            metadata=json.loads(row["metadata_json"] or "{}"),
        )

    def _decision_from_row(self, row: sqlite3.Row) -> Decision:
        return Decision(
            id=row["id"],
            project_id=row["project_id"],
            title=row["title"],
            reason=row["reason"],
            alternatives=json.loads(row["alternatives_json"] or "[]"),
            related_entities=json.loads(row["related_entities_json"] or "[]"),
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _event_from_row(self, row: sqlite3.Row) -> MemoryEvent:
        return MemoryEvent(
            id=row["id"],
            project_id=row["project_id"],
            event_type=row["event_type"],
            description=row["description"],
            metadata=json.loads(row["metadata_json"] or "{}"),
            created_at=row["created_at"],
        )

    def _document_from_row(self, row: sqlite3.Row) -> Document:
        return Document(
            id=row["id"],
            project_id=row["project_id"],
            kind=row["kind"],
            ref_id=row["ref_id"],
            title=row["title"],
            body=row["body"],
            file_path=row["file_path"],
            metadata=json.loads(row["metadata_json"] or "{}"),
            updated_at=row["updated_at"],
        )

    def _file_scan_from_row(self, row: sqlite3.Row) -> FileScan:
        return FileScan(
            project_id=row["project_id"],
            file_path=row["file_path"],
            content_hash=row["content_hash"],
            scanned_at=row["scanned_at"],
        )
