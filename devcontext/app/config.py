from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "DevContext Engine"
    db_path: Path
    max_file_bytes: int = 750_000


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    default_path = Path.cwd() / ".devcontext" / "devcontext.sqlite3"
    db_path = Path(os.getenv("DEVCONTEXT_DB_PATH", str(default_path))).expanduser()
    return Settings(db_path=db_path)
