from app.graph import run_research
from app.storage import save_research, cached_result, save_cache

def research(query: str, use_cache: bool = True) -> dict:
    if use_cache:
        cached = cached_result(query)
        if cached:
            return {**cached, "cached": True}
    result = run_research(query)
    metadata = {
        "plan": result.get("plan", {}),
        "analysis": result.get("analysis", {}),
        "sources": result.get("extracted_sources", []),
        "errors": result.get("errors", []),
    }
    research_id = save_research(query, result.get("report", ""), metadata)
    response = {
        "id": research_id,
        "query": query,
        "report": result.get("report", ""),
        "plan": result.get("plan", {}),
        "analysis": result.get("analysis", {}),
        "sources": result.get("extracted_sources", []),
        "errors": result.get("errors", []),
        "cached": False,
    }
    save_cache(query, response)
    return response
