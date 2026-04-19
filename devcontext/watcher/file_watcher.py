from __future__ import annotations

import hashlib
import time
from pathlib import Path

from devcontext.core.ingestion import IGNORED_DIRS, IngestionEngine
from devcontext.core.models import Project


class PollingWatcher:
    def __init__(self, engine: IngestionEngine, project: Project, interval_seconds: float = 3.0):
        self.engine = engine
        self.project = project
        self.interval_seconds = interval_seconds
        self._snapshot: dict[str, str] = {}

    def run_forever(self) -> None:
        print(f"Watching {self.project.root_path}")
        self.engine.ingest_project(self.project)
        self._snapshot = self._build_snapshot()
        while True:
            time.sleep(self.interval_seconds)
            current = self._build_snapshot()
            if current != self._snapshot:
                print("Change detected; updating DevContext memory.")
                self.engine.ingest_project(self.project)
                self._snapshot = current

    def _build_snapshot(self) -> dict[str, str]:
        root = Path(self.project.root_path).expanduser().resolve()
        snapshot: dict[str, str] = {}
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if any(part in IGNORED_DIRS for part in path.parts):
                continue
            if path.suffix.lower() not in {".py", ".ts", ".tsx", ".js", ".jsx"}:
                continue
            digest = hashlib.sha1()
            try:
                with path.open("rb") as handle:
                    for chunk in iter(lambda: handle.read(65536), b""):
                        digest.update(chunk)
            except OSError:
                continue
            snapshot[path.relative_to(root).as_posix()] = digest.hexdigest()
        return snapshot
