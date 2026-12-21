"""Start with empty user and patient tables. Optional guidelines stay local."""
import json
from app.config import get_settings
from app.models.database import GuidelineChunk, get_session_factory, init_db


def bootstrap() -> None:
    init_db()
    path = get_settings().resolved_who_chunks
    if not path.is_file():
        return
    with get_session_factory()() as db:
        for item in json.loads(path.read_text(encoding="utf-8")):
            if db.get(GuidelineChunk, item["chunk_id"]) is None:
                db.add(GuidelineChunk(
                    id=item["chunk_id"], source=item.get("source", "Local guideline"),
                    section=item.get("section", ""), text=item.get("text", ""),
                ))
        db.commit()
