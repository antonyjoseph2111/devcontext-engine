from __future__ import annotations

from functools import lru_cache

from devcontext.app.config import get_settings
from devcontext.core.ingestion import IngestionEngine
from devcontext.core.retrieval import RetrievalEngine
from devcontext.memory.sqlite_store import SQLiteStore


@lru_cache(maxsize=1)
def get_store() -> SQLiteStore:
    return SQLiteStore(get_settings().db_path)


def get_ingestion_engine() -> IngestionEngine:
    return IngestionEngine(get_store(), get_settings())


def get_retrieval_engine() -> RetrievalEngine:
    return RetrievalEngine(get_store())
