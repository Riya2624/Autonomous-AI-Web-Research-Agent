import feedparser
import requests
from app.config import settings

def search_arxiv(query: str, max_results: int = 4) -> list[dict]:
    """Search arXiv's public API; no API key is required."""
    if not settings.ENABLE_ARXIV:
        return []
    try:
        response = requests.get(
            "https://export.arxiv.org/api/query",
            params={"search_query": f"all:{query}", "start": 0, "max_results": max_results},
            timeout=settings.REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        feed = feedparser.parse(response.text)
        output = []
        for entry in feed.entries:
            output.append({
                "title": entry.get("title", "").replace("\n", " ").strip(),
                "url": entry.get("link", ""),
                "snippet": entry.get("summary", "").replace("\n", " ").strip()[:1200],
                "content": entry.get("summary", "").replace("\n", " ").strip()[:5000],
                "source": "arXiv",
                "domain": "arxiv.org",
                "query": query,
            })
        return output
    except Exception:
        # arXiv is an optional source; a failure should not stop web research.
        return []
