from app.llm import get_llm

SYSTEM = """You are a professional research report writer.
Write a balanced, well-structured Markdown report. Use only the supplied research analysis and
sources. Cite factual statements with source IDs [S1], [S2]. Include an executive summary,
research approach, key findings, cross-source verification, limitations, conclusion, and sources.
Do not invent source URLs, facts, statistics, or quotations. Clearly distinguish evidence from
interpretation. If evidence is weak, say so."""

def generate_report(query: str, plan: dict, analysis: dict, sources: list[dict]) -> str:
    source_lines = []
    for i, source in enumerate(sources, 1):
        source_lines.append(
            f"[S{i}] {source.get('title','Untitled')} | {source.get('url','')} | "
            f"{source.get('domain','')} | {source.get('source','Web')}"
        )
    prompt = (
        f"Research question: {query}\nResearch objective: {plan.get('objective', query)}\n\n"
        f"Analysis:\n{analysis}\n\nSources:\n" + "\n".join(source_lines)
    )
    response = get_llm().invoke([("system", SYSTEM), ("human", prompt)])
    return response.content if isinstance(response.content, str) else str(response.content)
