from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from devcontext.core.models import ParseOutput


class CodeParser(ABC):
    extensions: set[str] = set()

    def supports(self, path: Path) -> bool:
        return path.suffix.lower() in self.extensions

    @abstractmethod
    def parse(self, project_id: str, root_path: Path, file_path: Path, source: str) -> ParseOutput:
        raise NotImplementedError
