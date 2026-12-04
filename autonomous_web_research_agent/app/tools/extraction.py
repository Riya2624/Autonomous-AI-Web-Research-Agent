from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from app.config import settings

def extract_webpage(result: dict) -> dict:
    """Fetch and extract readable text from a search result URL."""
    url = result.get("url", "")
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return {**result, "content": "", "extraction_error": "Unsupported URL scheme"}
    try:
        response = requests.get(
            url,
            headers={"User-Agent": settings.USER_AGENT},
            timeout=settings.REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        if "text/html" not in content_type:
            return {**result, "content": result.get("snippet", ""), "extraction_error": "Non-HTML content"}
        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "svg"]):
            tag.decompose()
        title = soup.title.get_text(" ", strip=True) if soup.title else result.get("title", "")
        main = soup.find("main") or soup.find("article") or soup.body or soup
        text = " ".join(main.stripped_strings)
        return {
            **result,
            "title": title or result.get("title", ""),
            "content": text[:14000],
            "domain": parsed.netloc.lower(),
            "extraction_error": None,
        }
    except Exception as exc:
        return {
            **result,
            "content": result.get("snippet", ""),
            "domain": parsed.netloc.lower(),
            "extraction_error": str(exc)[:250],
        }

def extract_many(results: list[dict], limit: int | None = None) -> list[dict]:
    selected = results[: limit or settings.MAX_PAGES_TO_EXTRACT]
    output = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(extract_webpage, item) for item in selected]
        for future in as_completed(futures):
            output.append(future.result())
    return output
