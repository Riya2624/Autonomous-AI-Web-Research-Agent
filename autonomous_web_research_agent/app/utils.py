import json
import re
from typing import Any

def extract_json(text: str, fallback: dict[str, Any]) -> dict[str, Any]:
    """Parse JSON returned by an LLM, including JSON wrapped in Markdown fences."""
    if not isinstance(text, str):
        return fallback
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    try:
        value = json.loads(cleaned)
        return value if isinstance(value, dict) else fallback
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if match:
            try:
                value = json.loads(match.group(0))
                return value if isinstance(value, dict) else fallback
            except json.JSONDecodeError:
                pass
    return fallback

def truncate(text: str, limit: int = 5000) -> str:
    text = (text or "").strip()
    return text[:limit]
