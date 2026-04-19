from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:16]}"


class EntityType(StrEnum):
    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    API_ROUTE = "api_route"
    DATABASE_MODEL = "database_model"
    CONFIG = "config"
    DEPENDENCY = "dependency"
    FEATURE = "feature"
    TEST = "test"


class RelationType(StrEnum):
    CONTAINS = "contains"
    USES = "uses"
    DEPENDS_ON = "depends_on"
    IMPLEMENTED_IN = "implemented_in"
    IMPLEMENTED_BY = "implemented_by"
    CALLS = "calls"
    TESTS = "tests"
    RELATED_TO = "related_to"


class DecisionStatus(StrEnum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    REJECTED = "rejected"
    STALE = "stale"


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1)
    root_path: str = Field(min_length=1)


class Project(BaseModel):
    id: str
    name: str
    root_path: str
    created_at: str


class Entity(BaseModel):
    id: str
    project_id: str
    type: EntityType
    name: str
    file_path: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    summary: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now)


class Relationship(BaseModel):
    id: str
    project_id: str
    source_entity_id: str
    relation_type: RelationType
    target_entity_id: str
    confidence: float = 1.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class DecisionCreate(BaseModel):
    title: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    alternatives: list[str] = Field(default_factory=list)
    related_entities: list[str] = Field(default_factory=list)
    status: DecisionStatus = DecisionStatus.ACTIVE


class Decision(BaseModel):
    id: str
    project_id: str
    title: str
    reason: str
    alternatives: list[str] = Field(default_factory=list)
    related_entities: list[str] = Field(default_factory=list)
    status: DecisionStatus = DecisionStatus.ACTIVE
    created_at: str
    updated_at: str


class MemoryEvent(BaseModel):
    id: str
    project_id: str
    event_type: str
    description: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class Document(BaseModel):
    id: str
    project_id: str
    kind: str
    ref_id: str
    title: str
    body: str
    file_path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    updated_at: str = Field(default_factory=utc_now)


class IngestRequest(BaseModel):
    root_path: str | None = None
    force: bool = False


class IngestResult(BaseModel):
    project_id: str
    scanned_files: int
    skipped_files: int
    entities_upserted: int
    relationships_upserted: int
    documents_upserted: int
    events_created: int
    duration_ms: int


class QueryRequest(BaseModel):
    query: str = Field(min_length=1)
    max_context_items: int = Field(default=12, ge=1, le=40)


class RelevantFile(BaseModel):
    path: str
    score: float
    reason: str


class ContextPack(BaseModel):
    intent: str
    summary: str
    relevant_files: list[RelevantFile] = Field(default_factory=list)
    entities: list[Entity] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    decisions: list[Decision] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    memory_layers: dict[str, list[str]] = Field(default_factory=dict)
    prompt_brief: str


class ParseOutput(BaseModel):
    entities: list[Entity] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    documents: list[Document] = Field(default_factory=list)


class FileScan(BaseModel):
    project_id: str
    file_path: str
    content_hash: str
    scanned_at: str


def normalize_path(path: str | Path) -> str:
    return str(Path(path).expanduser().resolve())
