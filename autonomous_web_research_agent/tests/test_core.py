from app.tools.search import deduplicate_results
from app.storage import save_research, get_history
from app.utils import extract_json

def test_deduplicate_results():
    items = [
        {"url": "https://example.com/page#section", "title": "A"},
        {"url": "https://example.com/page", "title": "Duplicate"},
        {"url": "https://another.com", "title": "B"},
    ]
    output = deduplicate_results(items)
    assert len(output) == 2

def test_extract_json_with_fence():
    parsed = extract_json('```json\n{"ok": true}\n```', {})
    assert parsed == {"ok": True}

def test_history_round_trip(tmp_path, monkeypatch):
    from app import storage
    monkeypatch.setattr(storage.settings, "DATA_DIR", tmp_path)
    research_id = save_research("test query", "# Test report")
    record = get_history(research_id)
    assert record["query"] == "test query"
    assert record["report"] == "# Test report"
