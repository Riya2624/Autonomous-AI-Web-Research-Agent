import requests
from app.config import settings

SERPAPI_URL = "https://serpapi.com/search.json"

def serpapi_search(query: str, num_results: int | None = None) -> list[dict]:
    """Search Google through SerpAPI. Returns normalized organic results."""
    if not settings.SERPAPI_API_KEY:
        raise RuntimeError("SERPAPI_API_KEY is missing. Add it to your .env file.")
    params = {
        "engine": "google",
        "q": query,
        "api_key": settings.SERPAPI_API_KEY,
        "num": num_results or settings.MAX_SEARCH_RESULTS,
    }
    response = requests.get(SERPAPI_URL, params=params, timeout=settings.REQUEST_TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    results = []
    for item in payload.get("organic_results", []):
        link = item.get("link")
        if not link:
            continue
        results.append({
            "title": item.get("title", ""),
            "url": link,
            "snippet": item.get("snippet", ""),
            "source": "SerpAPI Google",
            "query": query,
            "position": item.get("position"),
        })
    return results

def google_news_search(query: str, num_results: int = 5) -> list[dict]:
    """Optional Google News search through SerpAPI."""
    if not settings.SERPAPI_API_KEY:
        return []
    params = {
        "engine": "google_news",
        "q": query,
        "api_key": settings.SERPAPI_API_KEY,
        "num": num_results,
    }
    response = requests.get(SERPAPI_URL, params=params, timeout=settings.REQUEST_TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    normalized = []
    for item in payload.get("news_results", []):
        link = item.get("link")
        if link:
            normalized.append({
                "title": item.get("title", ""),
                "url": link,
                "snippet": item.get("snippet", ""),
                "source": "SerpAPI Google News",
                "query": query,
            })
    return normalized

def deduplicate_results(results: list[dict]) -> list[dict]:
    seen, output = set(), []
    for result in results:
        url = (result.get("url") or "").split("#")[0].rstrip("/")
        if url and url not in seen:
            seen.add(url)
            result["url"] = url
            output.append(result)
    return output
