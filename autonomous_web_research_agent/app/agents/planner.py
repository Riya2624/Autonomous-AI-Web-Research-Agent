from app.llm import get_llm
from app.utils import extract_json
from app.config import settings

SYSTEM = """You are a research planning agent. Create a focused, efficient web research plan.
Return ONLY valid JSON with keys: objective (string), search_queries (array of 2-5 concise
queries), include_news (boolean), include_academic (boolean), success_criteria (array).
Do not invent findings. Avoid duplicate queries."""

def create_research_plan(query: str) -> dict:
    fallback = {
        "objective": query,
        "search_queries": [query],
        "include_news": False,
        "include_academic": True,
        "success_criteria": ["Find multiple relevant sources", "Support key claims with evidence"],
    }
    response = get_llm().invoke([
        ("system", SYSTEM),
        ("human", f"Research request: {query}\nGenerate a research plan with no more than {settings.MAX_SEARCH_QUERIES} search queries."),
    ])
    plan = extract_json(response.content, fallback)
    queries = plan.get("search_queries", [])
    if not isinstance(queries, list) or not queries:
        queries = [query]
    plan["search_queries"] = [str(q) for q in queries[:settings.MAX_SEARCH_QUERIES] if str(q).strip()]
    plan.setdefault("objective", query)
    plan.setdefault("include_news", False)
    plan.setdefault("include_academic", True)
    plan.setdefault("success_criteria", [])
    return plan
