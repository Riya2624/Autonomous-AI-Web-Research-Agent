import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from app.config import settings

def _safe_write(path: Path, payload: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)

def save_research(query: str, report: str, metadata: dict | None = None) -> str:
    research_id = hashlib.sha256(
        f"{query}:{datetime.now(timezone.utc).isoformat()}".encode()
    ).hexdigest()[:12]
    payload = {
        "id": research_id,
        "query": query,
        "report": report,
        "metadata": metadata or {},
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _safe_write(settings.DATA_DIR / "history" / f"{research_id}.json", payload)
    return research_id

def list_history(limit: int = 30) -> list[dict]:
    folder = settings.DATA_DIR / "history"
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    for path in folder.glob("*.json"):
        try:
            records.append(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(records, key=lambda x: x.get("created_at", ""), reverse=True)[:limit]

def get_history(research_id: str) -> dict | None:
    path = settings.DATA_DIR / "history" / f"{research_id}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None

def cached_result(query: str, max_age_hours: int = 24) -> dict | None:
    key = hashlib.sha256(query.strip().lower().encode()).hexdigest()
    path = settings.DATA_DIR / "cache" / f"{key}.json"
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        created = datetime.fromisoformat(data["created_at"])
        age = (datetime.now(timezone.utc) - created).total_seconds() / 3600
        return data if age <= max_age_hours else None
    except Exception:
        return None

def save_cache(query: str, payload: dict):
    key = hashlib.sha256(query.strip().lower().encode()).hexdigest()
    payload = {**payload, "created_at": datetime.now(timezone.utc).isoformat()}
    _safe_write(settings.DATA_DIR / "cache" / f"{key}.json", payload)
