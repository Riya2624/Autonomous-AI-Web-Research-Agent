from langgraph.graph import StateGraph, END
from app.schemas import ResearchState
from app.config import settings
from app.agents.planner import create_research_plan
from app.agents.analyst import analyze_research
from app.agents.reporter import generate_report
from app.tools.search import serpapi_search, google_news_search, deduplicate_results
from app.tools.extraction import extract_many
from app.tools.arxiv import search_arxiv

def planner_node(state: ResearchState) -> dict:
    return {"plan": create_research_plan(state["query"]), "iteration": 0, "errors": []}

def search_node(state: ResearchState) -> dict:
    plan = state["plan"]
    results = list(state.get("search_results", []))
    errors = list(state.get("errors", []))
    for query in plan.get("search_queries", []):
        try:
            results.extend(serpapi_search(query))
        except Exception as exc:
            errors.append(f"Search failed for '{query}': {str(exc)[:200]}")
    if plan.get("include_news"):
        try:
            results.extend(google_news_search(state["query"]))
        except Exception as exc:
            errors.append(f"News search failed: {str(exc)[:200]}")
    if plan.get("include_academic", True):
        results.extend(search_arxiv(state["query"]))
    results = deduplicate_results(results)
    extracted = extract_many(results) if settings.ENABLE_WEB_EXTRACTION else results
    return {
        "search_results": results,
        "extracted_sources": extracted,
        "errors": errors,
    }

def analyst_node(state: ResearchState) -> dict:
    analysis = analyze_research(
        state["query"],
        state.get("extracted_sources", []),
        state.get("iteration", 0),
    )
    return {"analysis": analysis}

def route_after_analysis(state: ResearchState) -> str:
    iteration = state.get("iteration", 0)
    max_iterations = state.get("max_iterations", settings.MAX_RESEARCH_ITERATIONS)
    analysis = state.get("analysis", {})
    if analysis.get("needs_more_research") and iteration < max_iterations:
        return "more_search"
    return "report"

def more_search_node(state: ResearchState) -> dict:
    analysis = state.get("analysis", {})
    followups = analysis.get("follow_up_queries", [])
    if not followups:
        return {"iteration": state.get("iteration", 0) + 1}
    new_results = list(state.get("search_results", []))
    errors = list(state.get("errors", []))
    for query in followups[:3]:
        try:
            new_results.extend(serpapi_search(str(query)))
        except Exception as exc:
            errors.append(f"Follow-up search failed: {str(exc)[:200]}")
    new_results = deduplicate_results(new_results)
    extracted = extract_many(new_results) if settings.ENABLE_WEB_EXTRACTION else new_results
    return {
        "search_results": new_results,
        "extracted_sources": extracted,
        "iteration": state.get("iteration", 0) + 1,
        "errors": errors,
    }

def report_node(state: ResearchState) -> dict:
    report = generate_report(
        state["query"],
        state.get("plan", {}),
        state.get("analysis", {}),
        state.get("extracted_sources", []),
    )
    return {"report": report}

def build_graph():
    graph = StateGraph(ResearchState)
    graph.add_node("planner", planner_node)
    graph.add_node("search", search_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("more_search", more_search_node)
    graph.add_node("report", report_node)
    graph.set_entry_point("planner")
    graph.add_edge("planner", "search")
    graph.add_edge("search", "analyst")
    graph.add_conditional_edges("analyst", route_after_analysis, {
        "more_search": "more_search",
        "report": "report",
    })
    graph.add_edge("more_search", "analyst")
    graph.add_edge("report", END)
    return graph.compile()

def run_research(query: str, max_iterations: int | None = None) -> dict:
    if not query or not query.strip():
        raise ValueError("Research query cannot be empty.")
    app = build_graph()
    initial: ResearchState = {
        "query": query.strip(),
        "plan": {},
        "search_results": [],
        "extracted_sources": [],
        "analysis": {},
        "report": "",
        "iteration": 0,
        "max_iterations": max_iterations if max_iterations is not None else settings.MAX_RESEARCH_ITERATIONS,
        "errors": [],
    }
    return app.invoke(initial)
