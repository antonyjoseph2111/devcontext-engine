from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from devcontext.app.config import get_settings
from devcontext.core.ingestion import IngestionEngine
from devcontext.core.models import DecisionCreate, IngestRequest, ProjectCreate, QueryRequest
from devcontext.core.onboarding import OnboardingBuilder
from devcontext.core.retrieval import RetrievalEngine
from devcontext.memory.sqlite_store import SQLiteStore
from devcontext.api.dependencies import get_ingestion_engine, get_retrieval_engine, get_store

router = APIRouter(prefix="/api")


@router.get("/runtime")
def runtime():
    settings = get_settings()
    return {"default_root": str(settings.db_path.parent.parent), "db_path": str(settings.db_path)}


@router.get("/projects")
def list_projects(store: SQLiteStore = Depends(get_store)):
    return store.list_projects()


@router.post("/projects")
def create_project(payload: ProjectCreate, store: SQLiteStore = Depends(get_store)):
    return store.create_project(payload)


@router.get("/projects/{project_id}")
def get_project(project_id: str, store: SQLiteStore = Depends(get_store)):
    project = store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/projects/{project_id}/ingest")
def ingest_project(
    project_id: str,
    payload: IngestRequest | None = None,
    store: SQLiteStore = Depends(get_store),
    engine: IngestionEngine = Depends(get_ingestion_engine),
):
    project = store.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    payload = payload or IngestRequest()
    return engine.ingest_project(project, root_path=payload.root_path, force=payload.force)


@router.post("/projects/{project_id}/query")
def query_project(
    project_id: str,
    payload: QueryRequest,
    store: SQLiteStore = Depends(get_store),
    retrieval: RetrievalEngine = Depends(get_retrieval_engine),
):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return retrieval.build_context_pack(project_id, payload.query, payload.max_context_items)


@router.post("/projects/{project_id}/decisions")
def create_decision(project_id: str, payload: DecisionCreate, store: SQLiteStore = Depends(get_store)):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    decision = store.add_decision(project_id, payload)
    store.add_event(
        project_id,
        "decision_logged",
        f"Logged decision: {decision.title}",
        {"decision_id": decision.id, "status": decision.status.value},
    )
    return decision


@router.get("/projects/{project_id}/decisions")
def list_decisions(project_id: str, store: SQLiteStore = Depends(get_store)):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.get_decisions(project_id)


@router.get("/projects/{project_id}/entities")
def list_entities(project_id: str, store: SQLiteStore = Depends(get_store)):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.get_entities(project_id)


@router.get("/projects/{project_id}/relationships")
def list_relationships(project_id: str, store: SQLiteStore = Depends(get_store)):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.get_relationships(project_id)


@router.get("/projects/{project_id}/events")
def list_events(project_id: str, store: SQLiteStore = Depends(get_store)):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return store.get_events(project_id)


@router.get("/projects/{project_id}/onboarding")
def onboarding(project_id: str, store: SQLiteStore = Depends(get_store)):
    if not store.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"markdown": OnboardingBuilder(store).build_markdown(project_id)}
