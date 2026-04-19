from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from devcontext.app.config import Settings
from devcontext.core.ingestion import IngestionEngine
from devcontext.core.models import DecisionCreate, ProjectCreate
from devcontext.core.retrieval import RetrievalEngine
from devcontext.memory.sqlite_store import SQLiteStore


class DevContextTests(unittest.TestCase):
    def test_ingests_fastapi_auth_and_retrieves_decision(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "auth.py").write_text(
                """
from fastapi import APIRouter
import jwt

router = APIRouter()

@router.post("/auth/login")
async def login_user(email: str, password: str):
    return {"access_token": "token"}
""".strip(),
                encoding="utf-8",
            )
            store = SQLiteStore(root / "memory.sqlite3")
            project = store.create_project(ProjectCreate(name="Demo", root_path=str(root)))
            settings = Settings(db_path=root / "memory.sqlite3", max_file_bytes=750_000)

            result = IngestionEngine(store, settings).ingest_project(project, force=True)
            self.assertEqual(result.scanned_files, 1)
            self.assertGreaterEqual(result.entities_upserted, 5)

            store.add_decision(
                project.id,
                DecisionCreate(
                    title="Use JWT for authentication",
                    reason="Stateless access tokens fit the FastAPI API design.",
                    alternatives=["server sessions"],
                    related_entities=["Auth System"],
                ),
            )

            context = RetrievalEngine(store).build_context_pack(project.id, "add refresh tokens", 12)
            self.assertEqual(context.intent, "modify_authentication")
            self.assertTrue(any(decision.title == "Use JWT for authentication" for decision in context.decisions))
            self.assertTrue(any(entity.type.value == "api_route" for entity in context.entities))
            self.assertIn("auth.py", "\n".join(file.path for file in context.relevant_files))

    def test_memory_diff_records_removed_entity(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            target = root / "service.py"
            target.write_text("def old_name():\n    return 1\n", encoding="utf-8")
            store = SQLiteStore(root / "memory.sqlite3")
            project = store.create_project(ProjectCreate(name="Demo", root_path=str(root)))
            settings = Settings(db_path=root / "memory.sqlite3", max_file_bytes=750_000)
            engine = IngestionEngine(store, settings)
            engine.ingest_project(project, force=True)

            target.write_text("def new_name():\n    return 2\n", encoding="utf-8")
            engine.ingest_project(project, force=True)
            events = store.get_events(project.id)
            self.assertTrue(any(event.event_type == "memory_removed" for event in events))


if __name__ == "__main__":
    unittest.main()
