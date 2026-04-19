from __future__ import annotations

import hashlib
import time
from pathlib import Path

from devcontext.app.config import Settings
from devcontext.core.models import FileScan, IngestResult, Project, utc_now
from devcontext.memory.sqlite_store import SQLiteStore
from devcontext.parsers.base import CodeParser
from devcontext.parsers.python_parser import PythonParser
from devcontext.parsers.typescript_parser import TypeScriptParser


IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".devcontext",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    ".next",
    ".venv",
    "venv",
    "env",
}


class IngestionEngine:
    def __init__(self, store: SQLiteStore, settings: Settings):
        self.store = store
        self.settings = settings
        self.parsers: list[CodeParser] = [PythonParser(), TypeScriptParser()]

    def ingest_project(self, project: Project, root_path: str | None = None, force: bool = False) -> IngestResult:
        start = time.perf_counter()
        root = Path(root_path or project.root_path).expanduser().resolve()
        scanned = skipped = entities = relationships = documents = events = 0

        if not root.exists():
            self.store.add_event(project.id, "ingest_failed", f"Root path does not exist: {root}", {"root_path": str(root)})
            return IngestResult(
                project_id=project.id,
                scanned_files=0,
                skipped_files=0,
                entities_upserted=0,
                relationships_upserted=0,
                documents_upserted=0,
                events_created=1,
                duration_ms=self._duration_ms(start),
            )

        for path in self._iter_code_files(root):
            parser = self._parser_for(path)
            if not parser:
                continue
            if path.stat().st_size > self.settings.max_file_bytes:
                skipped += 1
                continue
            rel_path = path.relative_to(root).as_posix()
            source = path.read_text(encoding="utf-8", errors="ignore")
            content_hash = hashlib.sha1(source.encode("utf-8")).hexdigest()
            previous = self.store.get_file_scan(project.id, rel_path)
            if previous and previous.content_hash == content_hash and not force:
                skipped += 1
                continue

            old_entities = self.store.get_entities_by_file(project.id, rel_path)
            output = parser.parse(project.id, root, path, source)
            self.store.delete_file_memory(project.id, rel_path)
            entities += self.store.upsert_entities(output.entities)
            relationships += self.store.upsert_relationships(output.relationships)
            documents += self.store.upsert_documents(output.documents)
            self.store.record_file_scan(
                FileScan(project_id=project.id, file_path=rel_path, content_hash=content_hash, scanned_at=utc_now())
            )
            scanned += 1
            events += self._record_diff(project.id, rel_path, old_entities, output.entities)

        self.store.add_event(
            project.id,
            "ingest_completed",
            f"Ingested {scanned} files and skipped {skipped} unchanged or oversized files.",
            {"scanned_files": scanned, "skipped_files": skipped},
        )
        events += 1
        return IngestResult(
            project_id=project.id,
            scanned_files=scanned,
            skipped_files=skipped,
            entities_upserted=entities,
            relationships_upserted=relationships,
            documents_upserted=documents,
            events_created=events,
            duration_ms=self._duration_ms(start),
        )

    def _iter_code_files(self, root: Path):
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if any(part in IGNORED_DIRS for part in path.parts):
                continue
            if self._parser_for(path):
                yield path

    def _parser_for(self, path: Path) -> CodeParser | None:
        for parser in self.parsers:
            if parser.supports(path):
                return parser
        return None

    def _record_diff(self, project_id: str, rel_path: str, old_entities, new_entities) -> int:
        old_names = {(entity.type.value, entity.name) for entity in old_entities}
        new_names = {(entity.type.value, entity.name) for entity in new_entities}
        added = sorted(new_names - old_names)
        removed = sorted(old_names - new_names)
        if not old_entities:
            self.store.add_event(
                project_id,
                "file_indexed",
                f"Indexed {rel_path} with {len(new_entities)} entities.",
                {"file_path": rel_path, "entity_count": len(new_entities)},
            )
            return 1
        count = 0
        if added:
            self.store.add_event(
                project_id,
                "memory_added",
                f"{rel_path} added {len(added)} remembered entities.",
                {"file_path": rel_path, "added": added[:20]},
            )
            count += 1
        if removed:
            self.store.add_event(
                project_id,
                "memory_removed",
                f"{rel_path} removed {len(removed)} remembered entities.",
                {"file_path": rel_path, "removed": removed[:20]},
            )
            count += 1
        return count

    def _duration_ms(self, start: float) -> int:
        return int((time.perf_counter() - start) * 1000)
