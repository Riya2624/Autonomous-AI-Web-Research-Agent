from app.llm import get_llm
from app.utils import extract_json

SYSTEM = """You are a careful research analyst and evidence verifier.
Use ONLY the supplied source material. Do not claim that a fact is verified merely because
one page says it. Compare sources, identify agreement and disagreement, and label uncertainty.
Return ONLY valid JSON with keys:
summary (string), key_findings (array of strings), cross_source_checks (array of strings),
limitations (array of strings), needs_more_research (boolean), follow_up_queries (array of strings).
A finding should include source IDs such as [S1] when possible."""

def analyze_research(query: str, sources: list[dict], iteration: int) -> dict:
    compact = []
    for i, source in enumerate(sources, 1):
        compact.append(
            f"[S{i}] {source.get('title','Untitled')}\nURL: {source.get('url','')}\n"
            f"Domain: {source.get('domain','')}\nContent: {(source.get('content') or source.get('snippet') or '')[:3500]}"
        )
    fallback = {
        "summary": "Research sources were collected. Review the source list for details.",
        "key_findings": [],
        "cross_source_checks": [],
        "limitations": ["Automated analysis could not be completed."],
        "needs_more_research": False,
        "follow_up_queries": [],
    }
    response = get_llm().invoke([
        ("system", SYSTEM),
        ("human", f"Research question: {query}\nIteration: {iteration}\n\nSOURCE MATERIAL:\n" + "\n\n".join(compact)),
    ])
    result = extract_json(response.content, fallback)
    for key, default in fallback.items():
        result.setdefault(key, default)
    return result
