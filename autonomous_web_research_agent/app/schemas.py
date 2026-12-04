from typing import Any, TypedDict

class ResearchState(TypedDict, total=False):
    query: str
    plan: dict[str, Any]
    search_results: list[dict[str, Any]]
    extracted_sources: list[dict[str, Any]]
    analysis: dict[str, Any]
    report: str
    iteration: int
    max_iterations: int
    errors: list[str]
